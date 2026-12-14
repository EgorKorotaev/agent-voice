"""Expose the verified local interpreter to compatible clients."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile

from . import __version__
from .voices import data_home

MODEL_SHA256 = "04cc9b1d08ce38bcaa9d02c488d80d3e6806d17f7eaa7c95982f36a3cbf50b2e"


def main():
    home=data_home()
    model=Path(os.environ.get("AGENT_VOICE_MODEL") or home/"models/v5_6_ru.pt").expanduser()
    if not model.is_file():
        raise SystemExit(f"Place the v5_6_ru.pt model at {model} or set AGENT_VOICE_MODEL.")
    with model.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=MODEL_SHA256:
            raise SystemExit("Unexpected v5_6_ru.pt checksum")
    home.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=home,delete=False) as tmp:
        tmp.write(os.fsencode(sys.executable))
    os.replace(tmp.name,home/"python-path")
    print(f"Agent Voice {__version__} · {home}")


if __name__=="__main__":
    main()
