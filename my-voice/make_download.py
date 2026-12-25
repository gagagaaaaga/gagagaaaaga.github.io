"""Pack app/ into my-voice.zip, the file people download. Run it after changing app/.

    python make_download.py          rebuild the zip
    python make_download.py --check  fail if the zip doesn't match app/
"""
import io
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["start.bat", "start.py", "README.md", "server.py", "train.py", "index.html", "passages.json", "requirements.txt", ".gitignore"]


def pack() -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            entry = zipfile.ZipInfo(f"my-voice/{name}", (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, (HERE / "app" / name).read_bytes())
    return data.getvalue()


def contents(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


if __name__ == "__main__":
    target = HERE / "my-voice.zip"
    if "--check" in sys.argv:
        if contents(target.read_bytes()) != contents(pack()):
            sys.exit("my-voice.zip is out of date. Run: python make_download.py")
    else:
        target.write_bytes(pack())
