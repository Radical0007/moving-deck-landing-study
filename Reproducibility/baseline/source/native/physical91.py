"""The intervention here is confined to the external deck motor."""
import math
from hashlib import sha256

import numpy as np


def motor_for_frequency(original, actual_hz):
    if actual_hz is None or actual_hz == 0.25:
        return original
    if actual_hz not in (0.225, 0.275):
        raise ValueError("Unexpected physical frequency")

    def motor(tick, motion, phase):
        assert motion == "NONUNIFORM"
        seconds = tick / 240
        ramp = min(1., 2 * seconds)
        smooth = ramp * ramp * (3. - 2. * ramp)
        return smooth * (.6 + .3 * np.sin(2 * np.pi * seconds * actual_hz + phase))

    return motor


def array_sha(value):
    return sha256(np.ascontiguousarray(value, dtype="<f8").tobytes()).hexdigest()


def seal_generation(row, actual_hz):
    seeds = row["seeds"]
    phase = float(np.random.default_rng(seeds["phase"]).uniform(0, 2 * math.pi))
    initial_y = float(np.random.default_rng(seeds["initial_y"]).uniform(-.2, .2))
    noise = np.random.default_rng(seeds["noise"]).normal(0, .015, (288, 3))
    t = np.arange(2880) / 240
    ramp = np.minimum(1., 2 * t)
    base = np.full(len(t), .6)
    if row["motion"] == "NONUNIFORM":
        if actual_hz == .25:
            arg = 2 * np.pi * t / 4
        else:
            arg = 2 * np.pi * t * actual_hz
        base += .3 * np.sin(arg + phase)
    return {
        "seed": row["fixed_seed"],
        "physical_frequency_hz": actual_hz,
        "original_x_y_z": [-.5, initial_y, 1.05],
        "phase": phase,
        "latent_noise_sha256": array_sha(noise),
        "motor_command_vector_sha256": array_sha(ramp * ramp * (3. - 2. * ramp) * base),
    }
