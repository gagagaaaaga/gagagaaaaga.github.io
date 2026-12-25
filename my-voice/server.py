"""My Voice: record your voice, then have VoxCPM2 speak new text with it.

Everything runs on this computer. The page is only served to this computer
(127.0.0.1), and recordings are only ever written to ./recordings.

Run:  start.bat          (Windows, sets everything up the first time)
      python server.py   (once the packages are installed)
"""
from __future__ import annotations

import argparse
import io
import json
import re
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
RECORDINGS = HERE / "recordings"
SPOKEN = HERE / "spoken"
PASSAGES = {p["id"]: p for p in json.loads((HERE / "passages.json").read_text(encoding="utf-8"))}

MODEL_ID = "openbmb/VoxCPM2"
MAX_UPLOAD = 40 * 1024 * 1024
MAX_TEXT = 5000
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
            recorded = [i for i in PASSAGES if (RECORDINGS / f"{i}.wav").exists()]
            self.reply({
                "status": self.engine.status,
                "detail": self.engine.detail,
                "passages": list(PASSAGES.values()),
                "recorded": recorded,
            })
        elif match := re.fullmatch(r"/audio/(recordings|spoken)/([\w-]+\.wav)", path):
            file = HERE / match[1] / match[2]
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
            if match := re.fullmatch(r"/api/record/([\w-]+)", self.path):
                self.record(match[1], data)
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
        match = re.fullmatch(r"/api/record/([\w-]+)", self.path)
        if not match or match[1] not in PASSAGES:
            return self.reply({"error": "Not found."}, 404)
        (RECORDINGS / f"{match[1]}.wav").unlink(missing_ok=True)
        self.reply({"ok": True})

    def record(self, passage: str, data: bytes) -> None:
        if passage not in PASSAGES:
            raise ValueError("I don't know that passage.")
        audio, rate, notes = clean_recording(data)
        RECORDINGS.mkdir(exist_ok=True)
        sf.write(RECORDINGS / f"{passage}.wav", audio, rate, subtype="PCM_24")
        self.reply({"seconds": round(len(audio) / rate, 1), "notes": notes})

    def speak(self, ask: dict) -> None:
        text = str(ask.get("text", "")).strip()
        passage = ask.get("passage")
        if not text:
            raise ValueError("Type something for your voice to say first.")
        if len(text) > MAX_TEXT:
            raise ValueError(f"That's too long. Keep it under {MAX_TEXT} characters.")
        if self.engine.status != "ready":
            raise ValueError(self.engine.detail)
        reference = RECORDINGS / f"{passage}.wav"
        if passage not in PASSAGES or not reference.exists():
            raise ValueError("Record that passage first.")
        steps = min(30, max(5, int(ask.get("steps", 10))))
        began = time.time()
        audio, rate = self.engine.speak(text, reference, PASSAGES[passage]["text"], steps)
        SPOKEN.mkdir(exist_ok=True)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000000:06d}.wav"
        sf.write(SPOKEN / name, audio, rate, subtype="PCM_16")
        self.reply({
            "url": f"/audio/spoken/{name}",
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

    Handler.engine = Engine()
    Handler.hosts = {f"localhost:{args.port}", f"127.0.0.1:{args.port}"}
    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except OSError:
        sys.exit(f"Port {args.port} is busy. My Voice may already be open at http://localhost:{args.port}, or another app is using it.")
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
