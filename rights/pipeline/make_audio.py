"""Optional extra: the spoken walkthrough of how know.your.rights. works.

Reads ../audio/transcript.md aloud and saves ../audio/how-know-your-rights-works.mp3,
the recording on how-it-works.html. It is not part of the search pipeline.

The voice is Kokoro, an open-source text-to-speech model (Apache-2.0), run on this
computer through ONNX Runtime with the kokoro-onnx package, voice "af_heart".
No online text-to-speech service is used.

How it works:
1. Downloads the two Kokoro model files (about 350 MB) into ./models/kokoro/ the
   first time.
2. Keeps the spoken paragraphs of the transcript. The title line (starting "#")
   and the italic note under it (starting "*") are not read aloud.
3. Rewrites a few spellings that sound wrong when read literally, for example
   "78 Stat. 243" would be read as "Stat period".
4. Speaks one sentence at a time, which keeps the voice steady, with a short
   pause after each sentence and a longer one after each paragraph.
5. Joins everything into one 24 kHz recording and has ffmpeg save it as a
   64 kbps mono MP3 with a title tag.

Run:  pip install kokoro-onnx soundfile numpy   (and install ffmpeg)
      python3 make_audio.py
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
AUDIO = HERE.parent / "audio"
MODEL_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILE, VOICES_FILE = "kokoro-v1.0.onnx", "voices-v1.0.bin"

SENTENCE_PAUSE = 0.18   # seconds of silence after each sentence
PARAGRAPH_PAUSE = 0.55  # extra silence after each paragraph
# Text that reads badly aloud -> what the voice should say instead.
SPOKEN_FIXES = {"Stat.": "Stat", "seven-oh-three": "seven oh three"}


def model_files(folder: Path) -> tuple[Path, Path]:
    """Return the Kokoro model and voices files, downloading any that are missing."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in (MODEL_FILE, VOICES_FILE):
        path = folder / name
        if not path.exists():
            print(f"downloading {name} (first run only)", file=sys.stderr, flush=True)
            partial = path.with_name(name + ".part")
            urllib.request.urlretrieve(MODEL_RELEASE + name, partial)
            partial.rename(path)
        paths.append(path)
    return paths[0], paths[1]


def spoken_paragraphs(transcript: str) -> list[str]:
    """The paragraphs to read aloud, with SPOKEN_FIXES applied."""
    paragraphs = []
    for block in transcript.split("\n\n"):
        block = block.strip()
        if not block or block.startswith(("#", "*")):
            continue
        for written, spoken in SPOKEN_FIXES.items():
            block = block.replace(written, spoken)
        paragraphs.append(block)
    return paragraphs


def main() -> None:
    parser = argparse.ArgumentParser(description="Read the transcript aloud into an MP3.")
    parser.add_argument("--transcript", type=Path, default=AUDIO / "transcript.md")
    parser.add_argument("--out", type=Path, default=AUDIO / "how-know-your-rights-works.mp3")
    parser.add_argument("--voice", default="af_heart", help="Kokoro voice name")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--models", type=Path, default=HERE / "models" / "kokoro",
                        help="folder for the Kokoro model files")
    args = parser.parse_args()

    model, voices = model_files(args.models)
    tts = Kokoro(str(model), str(voices))
    paragraphs = spoken_paragraphs(args.transcript.read_text(encoding="utf-8"))
    if not paragraphs:
        sys.exit(f"no spoken paragraphs found in {args.transcript}")

    pieces = []
    rate = 24000  # Kokoro's sample rate; create() reports it too
    for number, paragraph in enumerate(paragraphs, 1):
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            speech, rate = tts.create(sentence, voice=args.voice, speed=args.speed, lang="en-us")
            pieces += [speech, np.zeros(int(rate * SENTENCE_PAUSE), dtype=np.float32)]
        pieces.append(np.zeros(int(rate * PARAGRAPH_PAUSE), dtype=np.float32))
        print(f"paragraph {number}/{len(paragraphs)}", file=sys.stderr, flush=True)
    audio = np.concatenate(pieces)

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "speech.wav"
        sf.write(wav, audio, rate)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
             "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", "-id3v2_version", "3",
             "-metadata", "title=How know.your.rights. works",
             "-metadata", "artist=know.your.rights.", str(args.out)],
            check=True,
        )
    print(f"wrote {args.out} ({len(audio) / rate:.1f} seconds)")


if __name__ == "__main__":
    main()
