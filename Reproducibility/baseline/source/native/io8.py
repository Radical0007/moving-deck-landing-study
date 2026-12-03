"""Small run-root adapter for the unchanged native8.py episode entry."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


ROOT = Path.cwd()
AUTH = ROOT / "run.json"
PRIMARY = "MMAE-PERIODIC-MPC"
# The portable core never requests the historical privileged-current-state modes.
FRESH = "TRUE-FRESH-MPC"
KEEP = "TRUE-KEEP-MPC"
ZERO_COV = "TRUE-ZERO-COV-MPC"
ZERO_AGE = "TRUE-ZERO-AGE-MPC"
TRUE_MPC = "TRUE-CURRENT-MPC"
TRUE_ARMS = ()
NS = ""


def utc():
    return datetime.now(timezone.utc).isoformat()


def seed(row, stream):
    fields = (NS,row["role"],row["motion"],row["index"],stream)
    return int.from_bytes(sha256(":".join(map(str,fields)).encode()).digest()[:8],"big")


def read(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def save(path, obj):
    with Path(path).open("x",encoding="utf8",newline="\n") as stream:
        json.dump(obj,stream,ensure_ascii=False,allow_nan=False,indent=2)
        stream.write("\n")
    return obj


def append(path, obj):
    with Path(path).open("a",encoding="utf8",newline="\n") as stream:
        stream.write(json.dumps(obj,ensure_ascii=False,allow_nan=False)+"\n")


def file(identity, extension):
    if not identity or Path(identity).name != identity:
        raise ValueError(f"Invalid case identity {identity!r}")
    return ROOT / "raw" / f"{identity}.{extension}"


def savez(path, **arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream,**arrays)
    return Path(path)


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()
