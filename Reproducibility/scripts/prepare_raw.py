"""Verify the four release archives and unpack the 320 R02 flights for rescoring."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
JOB = ROOT / "Reproducibility/evidence/followup/LF-R02-E01/LF-R02-E01-J0001"

def verify_archives(raw):
    manifest = json.loads((ROOT / "Raw/manifest.json").read_text(encoding="utf-8"))
    for row in manifest:
        path = raw / row["name"]
        if not path.is_file():
            raise FileNotFoundError(f"Download {path.name} from the data-v1 release into {raw}.")
        with path.open("rb") as stream:
            valid = path.stat().st_size == row["bytes"] and hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"]
        if not valid:
            raise ValueError(f"Archive size or SHA-256 mismatch: {path}")
        print(f"Verified {path.name}")

def unpack_r02(raw):
    pins_path = JOB.parents[1] / "channel-audit/file_identities.jsonl"
    expected = {}
    for line in pins_path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        cid = row["case"]
        if Path(cid).name != cid or cid in (".", ".."):
            raise ValueError(f"Invalid case identifier {cid!r}")
        stem = f"cases/{cid}/raw/{cid}"
        expected[stem + ".npz"] = row["npz_sha256_verified_in_registered_job"]
        expected[stem + ".json"] = row["metadata_sha256_at_export"]
        expected[f"cases/{cid}/result.json"] = row["native_result_sha256_at_export"]
    with zipfile.ZipFile(raw / "R02_Native_Flights.zip") as archive:
        names = archive.namelist()
        if len(expected) != 960 or len(names) != len(expected) or set(names) != set(expected):
            raise ValueError("R02 archive contents differ from the registered 320 cases.")
        for name, digest in expected.items():
            target = JOB / name
            if target.is_file():
                with target.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                        continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
                temporary = Path(tmp.name)
            try:
                with archive.open(name) as source, temporary.open("wb") as dest:
                    shutil.copyfileobj(source, dest)
                with temporary.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                        raise ValueError(f"R02 file hash mismatch: {name}")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
    print("Verified 320 R02 flights against all 960 registered file hashes.")

def prepare(raw):
    verify_archives(raw)
    unpack_r02(raw)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "Raw")
    parser.add_argument("--verify-only", action="store_true", help="Check archive sizes and SHA-256 without extracting flights")
    options = parser.parse_args()
    if options.verify_only:
        verify_archives(options.raw.resolve())
    else:
        prepare(options.raw.resolve())

