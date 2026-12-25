"""My Voice: record a voice, then have VoxCPM2 speak new text with it.

Everything runs on this computer. The page is only served to this computer
(127.0.0.1). Each person gets a folder of their own under ./voices, holding their
name, their recordings and everything spoken in their voice.

Run:  start.bat          (Windows, sets everything up the first time)
      python server.py   (once the packages are installed)
"""
from __future__ import annotations

import argparse
import io
import json
import re
import secrets
import shutil
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
VOICES = HERE / "voices"
PASSAGES = {p["id"]: p for p in json.loads((HERE / "passages.json").read_text(encoding="utf-8"))}

MODEL_ID = "openbmb/VoxCPM2"
MAX_UPLOAD = 40 * 1024 * 1024
MAX_TEXT = 5000
MAX_NAME = 40
CHUNK_CHARS = 280  # long text is spoken in pieces this size, which keeps the voice steady


class Engine:
    """Loads the voice model in the background and speaks one request at a time."""

    def __init__(self) -> None:
        self.status = "loading"
        self.detail = "Loading the voice model. The first time, this downloads about 5 GB."
        self.model = None
        self.lock = threading.Lock()

    def load(self) -> None:
        try:
            import torch
            from voxcpm import VoxCPM

            # torch.compile is unreliable on Windows, so optimize stays off.
            self.model = VoxCPM.from_pretrained(MODEL_ID, load_denoiser=False, optimize=False)
            if torch.cuda.is_available():
                self.detail = f"Ready on {torch.cuda.get_device_name(0)}"
            else:
                self.detail = "Ready, but running without a graphics card, so it will be slow"
            self.status = "ready"
        except Exception as error:
            traceback.print_exc()
            self.status = "failed"
            self.detail = f"The voice model did not load: {error}"

    def speak(self, text: str, reference: Path, transcript: str, steps: int) -> tuple[np.ndarray, int]:
        rate = self.model.tts_model.sample_rate
        parts = []
        with self.lock:
            for chunk, pause in split_text(text):
                # The recording and its exact words together give the closest copy,
                # because the model carries on in the same tone and rhythm.
                wav = self.model.generate(
                    text=chunk,
                    prompt_wav_path=str(reference),
                    prompt_text=transcript,
                    reference_wav_path=str(reference),
                    inference_timesteps=steps,
                )
                parts += [np.asarray(wav, dtype=np.float32), np.zeros(int(pause * rate), dtype=np.float32)]
        return np.concatenate(parts[:-1]), rate


def split_text(text: str) -> list[tuple[str, float]]:
    """Split into (chunk, pause after it in seconds) at sentence ends and paragraphs."""
    chunks = []
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split())):
            if current and len(current) + len(sentence) > CHUNK_CHARS:
                chunks.append((current, 0.2))
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            chunks.append((current, 0.5))
    return chunks


def clean_recording(data: bytes) -> tuple[np.ndarray, int, list[str]]:
    """Trim silence at both ends, set the level, and note problems worth a retake."""
    audio, rate = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    frame = int(rate * 0.02)
    count = len(audio) // frame
    if count < 50:
        raise ValueError("That recording is too short. Read the whole passage, then press stop.")
    peak = float(np.abs(audio).max())
    if peak < 0.003:
        raise ValueError("I can't hear anything. Check that the right microphone is picked and not muted.")
    level = np.sqrt((audio[: count * frame].reshape(count, frame) ** 2).mean(axis=1) + 1e-12)
    loud = float(np.percentile(level, 90))
    quiet = float(np.percentile(level, 5))
    voiced = np.flatnonzero(level > max(loud * 0.05, quiet * 2))
    if len(voiced) == 0:
        raise ValueError("I can only hear background noise. Move closer to the mic and try again.")
    pad = int(0.15 * rate)
    start = max(0, voiced[0] * frame - pad)
    end = min(len(audio), (voiced[-1] + 1) * frame + pad)
    trimmed = audio[start:end]
    if len(trimmed) / rate < 4:
        raise ValueError("I only got a few seconds. Read the whole passage, then press stop.")

    notes = []
    if float((np.abs(audio) > 0.99).mean()) > 0.0001:
        notes.append("Too loud, so it's distorting. Back up a little and record it again.")
    if peak < 0.05:
        notes.append("Very quiet. Move closer to the mic for a better copy.")
    if 20 * np.log10(loud / quiet) < 20:
        notes.append("There's a lot of background noise. A quieter room will copy better.")
    return trimmed * (0.7 / peak), rate, notes


class Voice:
    """One person's folder: voice.json, recordings/ and spoken/."""

    def __init__(self, voice_id: str) -> None:
        self.id = voice_id
        self.folder = VOICES / voice_id
        self.recordings = self.folder / "recordings"
        self.spoken = self.folder / "spoken"

    @classmethod
    def find(cls, voice_id: object) -> Voice:
        voice = cls(str(voice_id))
        if not re.fullmatch(r"[0-9a-f]{8}", voice.id) or not (voice.folder / "voice.json").exists():
            raise ValueError("That voice isn't here any more.")
        return voice

    @classmethod
    def create(cls, name: str) -> Voice:
        name = " ".join(name.split())
        if not name:
            raise ValueError("Give this voice a name first.")
        if len(name) > MAX_NAME:
            raise ValueError(f"Keep the name under {MAX_NAME} characters.")
        if any(name.casefold() == voice.name.casefold() for voice in cls.all()):
            raise ValueError("There's already a voice with that name.")
        voice = cls(secrets.token_hex(4))
        voice.recordings.mkdir(parents=True)
        voice.spoken.mkdir()
        about = {"name": name, "created": time.strftime("%Y-%m-%d %H:%M:%S")}
        (voice.folder / "voice.json").write_text(json.dumps(about, ensure_ascii=False), encoding="utf-8")
        return voice

    @classmethod
    def all(cls) -> list[Voice]:
        found = [cls(file.parent.name) for file in VOICES.glob("*/voice.json")]
        return sorted(found, key=lambda voice: (voice.about["created"], voice.id))

    @property
    def about(self) -> dict:
        return json.loads((self.folder / "voice.json").read_text(encoding="utf-8"))

    @property
    def name(self) -> str:
        return self.about["name"]

    def recorded(self) -> list[str]:
        return [i for i in PASSAGES if (self.recordings / f"{i}.wav").exists()]


def adopt_first_version() -> None:
    """The first version held one unnamed voice. Move its files into a voice of their own."""
    old = [f for kind in ("recordings", "spoken") for f in (HERE / kind).glob("*.wav")]
    if not old:
        return
    named = [voice for voice in Voice.all() if voice.name == "My voice"]
    voice = named[0] if named else Voice.create("My voice")
    for file in old:
        target = voice.folder / file.parent.name / file.name
        if not target.exists():
            shutil.move(file, target)


class Handler(BaseHTTPRequestHandler):
    engine: Engine
    hosts: set[str]

    def log_message(self, *args) -> None:
        pass

    def allowed(self) -> bool:
        """Refuse other websites, so a page you visit can't use your voice."""
        origin = self.headers.get("Origin")
        ok = self.headers.get("Host") in self.hosts and (
            origin is None or origin.removeprefix("http://") in self.hosts
        )
        if not ok:
            self.reply({"error": "Only this computer can use My Voice."}, 403)
        return ok

    def reply(self, body: dict, code: int = 200) -> None:
        self.send(json.dumps(body).encode(), "application/json", code)

    def send(self, data: bytes, kind: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if not self.allowed():
            return
        path = self.path.split("?")[0]
        if path == "/":
            self.send((HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/state":
            self.reply({
                "status": self.engine.status,
                "detail": self.engine.detail,
                "passages": list(PASSAGES.values()),
                "voices": [{"id": v.id, "name": v.name, "recorded": v.recorded()} for v in Voice.all()],
            })
        elif match := re.fullmatch(r"/audio/([0-9a-f]{8})/(recordings|spoken)/([\w-]+\.wav)", path):
            file = VOICES / match[1] / match[2] / match[3]
            if file.exists():
                self.send(file.read_bytes(), "audio/wav")
            else:
                self.reply({"error": "That audio isn't there any more."}, 404)
        else:
            self.reply({"error": "Not found."}, 404)

    def do_POST(self) -> None:
        if not self.allowed():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > MAX_UPLOAD:
                self.close_connection = True
                return self.reply({"error": "That recording is too long."}, 413)
            data = self.rfile.read(size)
            if match := re.fullmatch(r"/api/voices/(\w+)/record/([\w-]+)", self.path):
                self.record(Voice.find(match[1]), match[2], data)
            elif self.path == "/api/voices":
                self.add_voice(json.loads(data))
            elif self.path == "/api/speak":
                self.speak(json.loads(data))
            else:
                self.reply({"error": "Not found."}, 404)
        except (ValueError, sf.LibsndfileError) as error:
            self.reply({"error": str(error)}, 400)
        except Exception as error:
            traceback.print_exc()
            self.reply({"error": f"Something went wrong: {error}"}, 500)

    def do_DELETE(self) -> None:
        if not self.allowed():
            return
        match = re.fullmatch(r"/api/voices/(\w+)(?:/record/([\w-]+))?", self.path)
        if not match or (match[2] and match[2] not in PASSAGES):
            return self.reply({"error": "Not found."}, 404)
        try:
            voice = Voice.find(match[1])
            if match[2]:
                (voice.recordings / f"{match[2]}.wav").unlink(missing_ok=True)
            else:
                shutil.rmtree(voice.folder)
        except ValueError as error:
            return self.reply({"error": str(error)}, 404)
        except OSError as error:
            return self.reply({"error": f"Some files are in use, so not everything was deleted: {error}"}, 500)
        self.reply({"ok": True})

    def add_voice(self, ask: dict) -> None:
        if ask.get("consent") is not True:
            raise ValueError("Tick the box to say this person agreed to have their voice copied.")
        self.reply({"id": Voice.create(str(ask.get("name", ""))).id})

    def record(self, voice: Voice, passage: str, data: bytes) -> None:
        if passage not in PASSAGES:
            raise ValueError("I don't know that passage.")
        audio, rate, notes = clean_recording(data)
        voice.recordings.mkdir(exist_ok=True)
        sf.write(voice.recordings / f"{passage}.wav", audio, rate, subtype="PCM_24")
        self.reply({"seconds": round(len(audio) / rate, 1), "notes": notes})

    def speak(self, ask: dict) -> None:
        text = str(ask.get("text", "")).strip()
        voice = Voice.find(ask.get("voice"))
        passage = ask.get("passage")
        if not text:
            raise ValueError("Type something to say first.")
        if len(text) > MAX_TEXT:
            raise ValueError(f"That's too long. Keep it under {MAX_TEXT} characters.")
        if self.engine.status != "ready":
            raise ValueError(self.engine.detail)
        reference = voice.recordings / f"{passage}.wav"
        if passage not in PASSAGES or not reference.exists():
            raise ValueError("Record that passage first.")
        steps = min(30, max(5, int(ask.get("steps", 10))))
        began = time.time()
        audio, rate = self.engine.speak(text, reference, PASSAGES[passage]["text"], steps)
        voice.spoken.mkdir(exist_ok=True)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000000:06d}.wav"
        sf.write(voice.spoken / name, audio, rate, subtype="PCM_16")
        self.reply({
            "url": f"/audio/{voice.id}/spoken/{name}",
            "seconds": round(len(audio) / rate, 1),
            "took": round(time.time() - began, 1),
        })


class Server(ThreadingHTTPServer):
    # On Windows, address reuse would let this take over a port another app is using.
    allow_reuse_address = sys.platform != "win32"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    VOICES.mkdir(exist_ok=True)
    Handler.engine = Engine()
    Handler.hosts = {f"localhost:{args.port}", f"127.0.0.1:{args.port}"}
    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except OSError:
        sys.exit(f"Port {args.port} is busy. My Voice may already be open at http://localhost:{args.port}, or another app is using it.")
    adopt_first_version()
    threading.Thread(target=Handler.engine.load, daemon=True).start()
    url = f"http://localhost:{args.port}"
    print(f"My Voice is open at {url}\nKeep this window open while you use it. Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
