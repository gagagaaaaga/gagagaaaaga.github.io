"""My Voice for the web: read a passage, type anything, hear it in your own voice.

The page is built in Python with Gradio, so it works in the browser on a phone,
laptop or PC. The voice model runs on the server's graphics card. Nobody's voice
is kept on the server: recordings live in the visitor's own browser, and are sent
along each time they press Speak.

    python app.py           only this computer can open it
    python app.py --share   also makes a link that works from anywhere, using Tailscale
"""
from __future__ import annotations

import argparse
import atexit
import base64
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import spaces  # must be imported before torch, so the shared graphics card works

# Everything visitors send goes in one folder of its own. It's wiped on the way out, and again
# on the way in, because closing the window on Windows doesn't give Python time to tidy up.
TEMP = Path(tempfile.gettempdir()) / "my-voice-web"
shutil.rmtree(TEMP, ignore_errors=True)
TEMP.mkdir(exist_ok=True)
os.environ["GRADIO_TEMP_DIR"] = str(TEMP)
atexit.register(shutil.rmtree, TEMP, ignore_errors=True)

import gradio as gr  # reads GRADIO_TEMP_DIR, so it comes after
import librosa
import numpy as np
import soundfile as sf
import torch
from voxcpm import VoxCPM

PASSAGES = {p["id"]: p for p in json.loads((Path(__file__).parent / "passages.json").read_text(encoding="utf-8"))}
MOODS = list(dict.fromkeys(p["mood"] for p in PASSAGES.values()))

MODEL_RATE = 16000  # what the voice model listens at, so nothing is lost by storing this
MAX_SECONDS = 30
MAX_TEXT = 400
SOUND_LIKE = 4  # recordings to match at once; several came out closer than one in our test
MAX_KEPT = 8  # what fits in a browser's storage

model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)


# ---------------------------------------------------------------- recordings


def clean(path: str) -> tuple[np.ndarray, list[str]]:
    """Trim silence, set the level, and note problems worth a retake."""
    audio, _ = librosa.load(path, sr=MODEL_RATE, mono=True, duration=MAX_SECONDS)
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    if peak < 0.003:
        raise gr.Error("I can't hear anything. Check that the microphone is allowed and not muted.")
    clipped = float((np.abs(audio) > 0.99).mean()) > 0.0001
    _, (start, end) = librosa.effects.trim(audio, top_db=35)
    pad = int(0.15 * MODEL_RATE)
    audio = audio[max(0, start - pad) : end + pad]
    if len(audio) < 4 * MODEL_RATE:
        raise gr.Error("I only got a few seconds. Read the whole passage, then press stop.")
    level = librosa.feature.rms(y=audio)[0]
    notes = []
    if clipped:
        notes.append("It's a bit too loud. Hold the phone or mic further away and try again.")
    if 20 * np.log10(np.percentile(level, 90) / (np.percentile(level, 5) + 1e-6)) < 20:
        notes.append("There's a lot of background noise. A quieter room will copy better.")
    return audio * (0.7 / peak), notes


def pack(audio: np.ndarray) -> str:
    data = io.BytesIO()
    sf.write(data, audio, MODEL_RATE, format="FLAC", subtype="PCM_16")
    return base64.b64encode(data.getvalue()).decode()


def unpack(text: str) -> np.ndarray:
    return sf.read(io.BytesIO(base64.b64decode(text)), dtype="float32")[0]


def kept(saved: object) -> dict[str, str]:
    """Recordings from the visitor's browser, ignoring anything that isn't one of ours."""
    if not isinstance(saved, dict):
        return {}
    return {i: s for i, s in saved.items() if i in PASSAGES and isinstance(s, str) and len(s) < 2_000_000}


# ------------------------------------------------------------------- speaking


def split_text(text: str) -> list[str]:
    chunks, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
        if current and len(current) + len(sentence) > 280:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    return [*chunks, current]


def seconds_needed(text: str, *_: object) -> int:
    """Ask for only as much graphics card time as the line needs. Shorter waits, fairer sharing."""
    return min(120, 25 + len(text) // 8)


@spaces.GPU(duration=seconds_needed)
def generate(text: str, chosen: str, transcript: str, reference: str) -> tuple[int, np.ndarray]:
    rate = model.tts_model.sample_rate
    parts = []
    for chunk in split_text(text):
        wav = model.generate(
            text=chunk, prompt_wav_path=chosen, prompt_text=transcript, reference_wav_path=reference
        )
        parts += [np.asarray(wav, dtype=np.float32), np.zeros(rate // 5, dtype=np.float32)]
    return rate, np.concatenate(parts[:-1])


def speak(text: str, passage: str | None, saved: object) -> tuple[int, np.ndarray]:
    text, saved = (text or "").strip(), kept(saved)
    if not saved:
        raise gr.Error("Record a passage first.")
    if not text:
        raise gr.Error("Type something to say first.")
    if len(text) > MAX_TEXT:
        raise gr.Error(f"Keep it under {MAX_TEXT} characters.")
    if passage not in saved:
        passage = next(iter(saved))
    mood = PASSAGES[passage]["mood"]
    others = sorted((i for i in saved if i != passage), key=lambda i: PASSAGES[i]["mood"] != mood)
    with tempfile.TemporaryDirectory(dir=TEMP) as folder:
        chosen, reference = f"{folder}/chosen.wav", f"{folder}/reference.wav"
        clips = [unpack(saved[i]) for i in [passage, *others][:SOUND_LIKE]]
        gap = np.zeros(MODEL_RATE // 5, dtype=np.float32)
        sf.write(chosen, clips[0], MODEL_RATE)
        sf.write(reference, np.concatenate([part for clip in clips for part in (clip, gap)]), MODEL_RATE)
        rate, audio = generate(text, chosen, PASSAGES[passage]["text"], reference)
    return rate, (np.clip(audio, -1, 1) * 32767).astype(np.int16)


# ----------------------------------------------------------------------- page


def passage_choices(mood: str) -> list[tuple[str, str]]:
    return [(p["title"], i) for i, p in PASSAGES.items() if p["mood"] == mood]


def words(passage: str) -> str:
    return PASSAGES[passage]["text"]


def pick_mood(mood: str) -> tuple:
    choices = passage_choices(mood)
    return gr.update(choices=choices, value=choices[0][1]), words(choices[0][1])


def recorded_choices(saved: dict[str, str]) -> list[tuple[str, str]]:
    return [(f"{PASSAGES[i]['mood']}: {PASSAGES[i]['title']}", i) for i in PASSAGES if i in saved]


def summary(saved: dict[str, str]) -> str:
    if not saved:
        return "No recordings yet. One is enough to start, and four or more copy better."
    more = "" if len(saved) >= SOUND_LIKE else " Four or more copy better."
    return f"**{len(saved)} of up to {MAX_KEPT} recorded.**{more}"


def show(saved: object) -> tuple:
    saved = kept(saved)
    choices = recorded_choices(saved)
    return summary(saved), gr.update(choices=choices, value=choices[-1][1] if choices else None)


def save(path: str | None, agreed: bool, passage: str, saved: object) -> tuple:
    if not path:
        raise gr.Error("Press record and read the passage first.")
    if not agreed:
        raise gr.Error("Tick the box to say this is your voice, or that its owner agreed.")
    saved = kept(saved)
    if passage not in saved and len(saved) >= MAX_KEPT:
        raise gr.Error(f"You have {MAX_KEPT} recordings, which is plenty. Delete them to start over.")
    audio, notes = clean(path)
    Path(path).unlink(missing_ok=True)
    saved = {**saved, passage: pack(audio)}
    for note in notes:
        gr.Warning(note)
    mood = PASSAGES[passage]["mood"]
    left = [i for i in PASSAGES if i not in saved]
    following = next((i for i in left if PASSAGES[i]["mood"] == mood), left[0])
    mood = PASSAGES[following]["mood"]
    return (
        saved,
        None,
        summary(saved),
        gr.update(choices=recorded_choices(saved), value=passage),
        mood,
        gr.update(choices=passage_choices(mood), value=following),
        words(following),
    )


def forget() -> tuple:
    gr.Info("Your recordings are deleted from this browser.")
    return {}, None, summary({}), gr.update(choices=[], value=None), None


FIRST = next(iter(PASSAGES))
THEME = gr.themes.Base(primary_hue="amber", neutral_hue="stone", font=["Segoe UI", "system-ui", "sans-serif"]).set(
    button_primary_background_fill="#8c1c2b",
    button_primary_background_fill_hover="#731521",
    button_primary_background_fill_dark="#a82639",
    button_primary_background_fill_hover_dark="#8c1c2b",
    button_primary_text_color="#ffffff",
    button_primary_text_color_dark="#ffffff",
)
CSS = """
.gradio-container{max-width:760px!important;margin:auto}
#words{background:#8c1c2b;border-radius:12px;padding:22px}
#words p{color:#fff4ee;font-size:clamp(21px,5.2vw,28px);line-height:1.4;margin:0}
button.lg{min-height:48px}
.tab-container button.selected{color:#8c1c2b!important}
.dark .tab-container button.selected{color:#ff9d8f!important}
footer{display:none!important}
"""

with gr.Blocks(title="My Voice", delete_cache=(900, 2700), analytics_enabled=False) as page:
    recordings = gr.BrowserState({}, storage_key="my-voice", secret="kept-in-your-own-browser")

    gr.Markdown("# My Voice\nRead a passage out loud, type anything, and hear it in your own voice.")

    with gr.Tabs() as tabs:
        with gr.Tab("1. Record", id="record"):
            with gr.Row():
                mood = gr.Dropdown(MOODS, value=MOODS[0], label="Mood", filterable=False, min_width=240)
                passage = gr.Dropdown(
                    passage_choices(MOODS[0]), value=FIRST, label="Passage", filterable=False, min_width=240
                )
            script = gr.Markdown(words(FIRST), elem_id="words")
            mic = gr.Audio(
                sources=["microphone", "upload"], type="filepath", label="Read it the way you'd really say it"
            )
            agreed = gr.Checkbox(label="This is my own voice, or its owner is with me and agreed to have it copied.")
            save_button = gr.Button("Save recording", variant="primary")
            count = gr.Markdown(summary({}))
        with gr.Tab("2. Speak", id="speak"):
            text = gr.Textbox(
                "Hey, it's me. Well, sort of. I typed this, and now you're hearing it in my voice.",
                label="What should your voice say?",
                lines=4,
                max_length=MAX_TEXT,
            )
            like = gr.Dropdown([], label="Mood to speak in, from your recordings", filterable=False)
            speak_button = gr.Button("Speak", variant="primary")
            result = gr.Audio(label="Your voice", interactive=False, autoplay=True, format="mp3", buttons=["download"])

    with gr.Accordion("Where your recordings go", open=False):
        gr.Markdown(
            "They're kept in this browser, on this device. When you press Speak, up to four are sent to the "
            "server to be copied. The server deletes its temporary copies within about an hour, and nothing is "
            "used for training. Don't use a copy to make people think someone really said something."
        )
        forget_button = gr.Button("Delete my recordings")

    page.load(show, recordings, [count, like], show_progress="hidden")
    mood.input(
        pick_mood,
        mood,
        [passage, script],
        show_progress="hidden",
    )
    passage.input(words, passage, script, show_progress="hidden")
    save_button.click(save, [mic, agreed, passage, recordings], [recordings, mic, count, like, mood, passage, script])
    speak_button.click(speak, [text, like, recordings], result, concurrency_limit=1)
    forget_button.click(forget, None, [recordings, mic, count, like, result])


def tailscale() -> str:
    """Where Tailscale is installed. It makes the public link.

    Gradio's own share links need a helper that Windows Defender blocks as potentially unwanted.
    """
    installed = Path(os.environ.get("ProgramFiles", "")) / "Tailscale" / "tailscale.exe"
    found = shutil.which("tailscale") or (str(installed) if installed.is_file() else None)
    if not found:
        raise SystemExit("Sharing needs Tailscale, which is free. Install it from https://tailscale.com/download")
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--share", action="store_true", help="make a link anyone can open")
    args = parser.parse_args()
    link_maker = tailscale() if args.share else None
    _, address, _ = page.queue(max_size=20).launch(
        prevent_thread_lock=args.share,
        theme=THEME,
        css=CSS,
        max_file_size="20mb",
        run_history=False,  # it would keep extra copies of people's voices in the browser
    )
    if link_maker:
        # Runs in this window and stops with it, so closing the window closes the link.
        subprocess.run([link_maker, "funnel", str(urlsplit(address).port)])
