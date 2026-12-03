"""Locate the real Windows binary and stage only the assets the task opens."""

from importlib import import_module, metadata
import os
import platform
from pathlib import Path
import shutil
import sys

from .records import ROOT, read_json, relative_path, sha_file


VENDOR = ROOT / "vendor"
BULLET = VENDOR / "pybullet-win311"
GYM = VENDOR / "gym-pybullet-drones"
NATIVE = ROOT / "source" / "native"
MODULE = "pybullet.cp311-win_amd64.pyd"
ZLIB = "zlib.dll"
ASSETS = {
    "cf2x.urdf":GYM/"gym_pybullet_drones"/"assets"/"cf2x.urdf",
    "cf2.dae":GYM/"gym_pybullet_drones"/"assets"/"cf2.dae",
    "plane.urdf":BULLET/"pybullet_data"/"plane.urdf",
    "plane100.obj":BULLET/"pybullet_data"/"plane100.obj",
    "plane.mtl":BULLET/"pybullet_data"/"plane.mtl",
    "checker_blue.png":BULLET/"pybullet_data"/"checker_blue.png",
}


def fingerprints():
    manifest = read_json(ROOT/"provenance"/"source_manifest.json")
    return {x["path"]:x["sha256"] for x in manifest["exact_copies"]}


def stage_assets(destination):
    stage = Path(destination).resolve()
    try:
        str(stage).encode("ascii")
    except UnicodeEncodeError as e:
        raise ValueError("Use an ASCII-only --assets path. The archived Windows Bullet loader could not load Chinese URDF paths.") from e
    stage.mkdir(parents=True,exist_ok=True)
    known = fingerprints()
    items = {}
    for name, packaged in ASSETS.items():
        source_sha=known[packaged.relative_to(ROOT).as_posix()]
        if sha_file(packaged)!=source_sha:
            raise ValueError(f"Changed packaged asset: {packaged}")
        target=stage/name
        if not target.exists():
            with packaged.open("rb") as source, target.open("xb") as output:
                shutil.copyfileobj(source,output)
        if target.resolve().parent!=stage or sha_file(target)!=source_sha:
            raise ValueError(f"Existing staging asset does not match. Use a different --assets directory: {target}")
        items[name]=source_sha
    return stage,items


def load(assets):
    """Import the exact native port. This function never opens a World."""
    if sys.platform!="win32" or sys.version_info[:2]!=(3,11) or platform.machine().lower() not in ("amd64","x86_64"):
        raise RuntimeError("Native reproduction needs Windows x64 and CPython 3.11 for the vendored PyBullet binary.")
    known = fingerprints()
    binary_ids = {name: known[(BULLET/name).relative_to(ROOT).as_posix()] for name in (MODULE, ZLIB)}
    for name, expected in binary_ids.items():
        if sha_file(BULLET/name)!=expected:
            raise ValueError(f"Local binary does not match the archived executable fingerprint: {name}")
    versions={p:metadata.version(p) for p in ("numpy","scipy","gymnasium","Pillow","matplotlib")}
    for p, original in (("numpy","1.26.3"),("scipy","1.14.1"),("gymnasium","0.29.1")):
        if versions[p]!=original:
            raise RuntimeError(f"The frozen {p} version is {original}, current version is {versions[p]}.")
    staged, asset_ids = stage_assets(assets)
    # Add only this repository's pinned loaders, only during a native command.
    paths=(str(NATIVE),str(GYM),str(BULLET))
    sys.path[:0]=[x for x in paths if x not in sys.path]
    with os.add_dll_directory(str(BULLET)):
        bullet=import_module("pybullet")
    if Path(bullet.__file__).resolve()!=(BULLET/MODULE).resolve():
        raise RuntimeError("A different PyBullet was loaded before the repository's binary.")
    bridge=import_module("native_bullet")
    bridge.ASSETS=staged
    return import_module("native8"),dict(
        pybullet="3.2.5",binary_sha256=binary_ids,native_worlds_created=0,
        python=platform.python_version(),analysis_and_runtime_versions=versions,assets=asset_ids,
        local_asset_stage=str(staged))
