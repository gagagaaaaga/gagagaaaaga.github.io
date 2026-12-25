"""Set My Voice up the first time, then open it. start.bat runs this.

Everything is installed into .venv in this folder, so nothing else on the
computer changes. If setup is interrupted, running it again carries on.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
READY = VENV / "ready.txt"
PYTHON = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")

# Newer PyTorch (2.16) stops the voice model from loading, so the version is fixed.
TORCH = ["torch==2.11.0", "torchaudio==2.11.0"]
WITH_NVIDIA = "https://download.pytorch.org/whl/cu128"
WITHOUT_NVIDIA = "https://download.pytorch.org/whl/cpu"


def has_nvidia_card() -> bool:
    tool = shutil.which("nvidia-smi")
    return bool(tool) and subprocess.run([tool], capture_output=True).returncode == 0


def pip(*args: str) -> None:
    subprocess.run([str(PYTHON), "-m", "pip", "install", *args], check=True)


def set_up() -> None:
    print("Setting up My Voice. This happens once and can take a while.\n")
    if has_nvidia_card():
        source = WITH_NVIDIA
    else:
        source = WITHOUT_NVIDIA
        print("No NVIDIA graphics card found. My Voice will still work, but every")
        print("sentence will take a lot longer to speak.\n")
    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    pip("--upgrade", "pip")
    pip(*TORCH, "--index-url", source)
    pip("-r", str(HERE / "requirements.txt"))
    READY.write_text("ok\n")


def main() -> int:
    if sys.version_info[:2] != (3, 11):
        print("My Voice needs Python 3.11. Run it with start.bat, or: py -3.11 start.py")
        return 1
    if not READY.exists():
        try:
            set_up()
        except (subprocess.CalledProcessError, OSError) as error:
            print(f"\nSetup did not finish: {error}")
            print("Check the internet connection and free disk space, then start it again.")
            print("It picks up where it stopped.")
            return 1
    return subprocess.run([str(PYTHON), str(HERE / "server.py"), *sys.argv[1:]]).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
