"""Pinned upstream imports and a narrow, checked Bullet asset-path adapter."""

from contextlib import contextmanager
from pathlib import Path

import pybullet as p
from gym_pybullet_drones.control.DSLPIDControl import DSLPIDControl
from gym_pybullet_drones.envs.CtrlAviary import CtrlAviary
from gym_pybullet_drones.utils.enums import DroneModel, Physics


ASSETS = None


@contextmanager
def fixed_scene_files():
    if ASSETS is None:
        raise RuntimeError("The frozen asset directory has not been prepared.")
    original = p.loadURDF
    sources = {name: str(ASSETS/name) for name in ("plane.urdf","cf2x.urdf")}

    def load(file_name, *args, **kwargs):
        target = sources.get(Path(file_name).name,str(file_name))
        return original(target,*args,**kwargs)

    p.loadURDF = load
    try:
        yield
    finally:
        p.loadURDF = original
