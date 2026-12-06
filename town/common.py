import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".town"
OUT = ROOT / "out"
FPS = 30
RATE = 24000


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", delete=False
    ) as tmp:
        json.dump(value, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def digest(path):
    with Path(path).open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def key(*data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def executable(name):
    explicit = os.environ.get("TOWN_" + name.upper())
    path = shutil.which(explicit or name)
    if not path and not explicit and name == "blender" and os.name == "nt":
        installs = (
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Blender Foundation"
        )
        path = next(
            iter(sorted(installs.glob("Blender */blender.exe"), reverse=True)), None
        )
    if not path:
        raise ValueError(f"Install {name} or set TOWN_{name.upper()} to its executable")
    return str(path)


def run(args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)
