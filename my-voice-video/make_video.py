"""Build the scenes, then have HyperFrames render them to video.mp4.

    pip install -r requirements.txt
    python make_video.py            the whole video (about 25 minutes long)
    python make_video.py 60 90      only seconds 60 to 90, to check a change

Needs Node.js 22.19 or newer and FFmpeg. The first run downloads HyperFrames.
"""
import shutil
import subprocess
import sys

import build
from film import HERE


def main() -> int:
    npx = shutil.which("npx")
    if not npx or not shutil.which("ffmpeg"):
        print("This needs Node.js 22.19 or newer, and FFmpeg.")
        return 1
    build.main()
    command = [npx, "--yes", "hyperframes@0.10.70", "render", str(HERE / "project"), "-o", str(HERE / "video.mp4")]
    if len(sys.argv) == 3:
        command += ["--start", sys.argv[1], "--end", sys.argv[2]]
    return subprocess.run(command).returncode


if __name__ == "__main__":
    sys.exit(main())
