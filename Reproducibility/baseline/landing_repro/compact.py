"""Verbatim numerical functions extracted from the listed frozen source."""

import numpy as np


# Timing constants from the same frozen native_run.py.
OBS = 10
INNER = 5


def compact(raw):
    st, phy, motors, obs, out, inner = (raw[x] for x in (
        "states","physical","motors","measurements","outer","inner"))
    assert len(st) <= 2881 and len(phy) <= 2880 and len(out) <= 144 and len(inner) <= 576 and len(obs) <= 288
    assert np.array_equal(phy[:,0], np.arange(1,len(st)))
    assert np.array_equal(motors[:,0], np.arange(len(st)-1))
    assert np.array_equal(obs[:,0], np.arange(len(obs))*OBS)
    assert np.array_equal(obs[:,5], np.arange(len(obs)))
    assert np.array_equal(inner[:,0], np.arange(len(inner))*INNER)
    return {"states":st, "physical_speed":phy[:,1], "physical_flags":phy[:,2:].astype("u1"),
            "motor_rpm":motors[:,1:], "measurement_xyz":obs[:,2:5],
            "measurement_released":obs[:,1].astype("u1"), "outer":out, "inner_requested":inner[:,9:13],
            "noise":raw["noise"]}


def contact_projection(raw, metadata):
    """Retain exact native geometric witnesses and the force sum by physical tick."""
    c = raw["contacts"]
    n = len(raw["physical"])
    result = np.full((n,11), np.nan, dtype="<f8")
    result[:,10] = 0.
    good = (c[:,13] <= 1e-8) | (c[:,14] > 0)
    deck = good & (c[:,1] == metadata["physical"]["deck"])
    ground = good & (c[:,1] == metadata["physical"]["ground"])
    top = deck & (c[:,6] >= .95) & (np.abs(c[:,12]-.25) <= .002)
    assert np.all(~good | deck | ground)
    for chosen, left, right, fields in ((top,0,4,[6,12,13,14]),(deck & ~top,4,8,[6,12,13,14]),
                                        (ground,8,10,[13,14])):
        selected = c[chosen]
        if len(selected):
            assert np.isfinite(selected[:,fields]).all()
            _, first = np.unique(selected[:,0], return_index=True)
            selected = selected[first]
            frame = selected[:,0].astype(int)-1
            assert np.all((frame >= 0)&(frame < n))
            result[frame,left:right] = selected[:,fields]
    np.add.at(result[:,10], c[top,0].astype(int)-1, c[top,14])
    masks = np.stack((np.isfinite(result[:,0])|np.isfinite(result[:,4]),
                      np.isfinite(result[:,0]),np.isfinite(result[:,8])),axis=1)
    assert np.array_equal(masks, raw["physical"][:,2:5] > 0)
    return result
