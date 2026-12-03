"""Check every distributed payload and every sealed input without starting physics."""
import csv, hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def digest(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
manifest=root/'manifest/package_sha256.csv'
with manifest.open(encoding='utf8') as f: rows=list(csv.DictReader(f))
for r in rows:
    p=root/r['path']
    if p.stat().st_size!=int(r['bytes']) or digest(p)!=r['sha256']:raise ValueError(r['path'])
sealed=json.loads((root/'protocols/extension/seal.json').read_text(encoding='utf8'))['sha256']
for path,expected in sealed.items():
    if digest(root/path)!=expected:raise ValueError(path)
print(f"Verified {len(rows)} packaged payloads and {len(sealed)} sealed scientific inputs.")
