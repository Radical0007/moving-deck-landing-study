"""Compact, index-checked native traces for a variable observation horizon."""

import numpy as np


# Timing constants from the same frozen native_run.py.
OBS = 10
INNER = 5


def compact(raw):
    st, phy, motors, obs, out, inner = (raw[x] for x in (
        "states","physical","motors","measurements","outer","inner"))
    assert len(st) == len(phy)+1 and len(out) <= (len(phy)+19)//20 and len(inner) <= (len(phy)+4)//5 and len(obs) == (len(phy)+9)//10
    assert np.array_equal(phy[:,0], np.arange(1,len(st)))
    assert np.array_equal(motors[:,0], np.arange(len(st)-1))
    assert np.array_equal(obs[:,0], np.arange(len(obs))*OBS)
    assert np.array_equal(obs[:,5], np.arange(len(obs)))
    assert np.array_equal(inner[:,0], np.arange(len(inner))*INNER)
    return {"states":st, "physical_speed":phy[:,1], "physical_flags":phy[:,2:].astype("u1"),
            "motor_rpm":motors[:,1:], "measurement_xyz":obs[:,2:5],
            "measurement_released":obs[:,1].astype("u1"), "outer":out, "inner_requested":inner[:,9:13],
            "noise":raw["noise"]}






def as_int_ranges(mask):
    f = np.flatnonzero(np.diff(np.r_[False,mask,False]))
    return list(zip(f[::2],f[1::2]))


def scorer(raw, meta):
    s = raw["states"]
    n = meta["steps"]
    assert s.shape == (n+1,19) and len(raw["physical_flags"]) == n
    witnesses = raw["contact_witnesses"]
    top, side, ground = witnesses[:,:4], witnesses[:,4:8], witnesses[:,8:10]
    top_e = np.isfinite(top[:,0])
    side_e = np.isfinite(side[:,0])
    earth = np.isfinite(ground[:,0])
    assert np.all((top[top_e,0]>=.95)&(np.abs(top[top_e,1]-.25)<=.002))
    assert np.all((side[side_e,0]<.95)|(np.abs(side[side_e,1]-.25)>.002))
    assert np.all((top[top_e,2]<=1e-8)|(top[top_e,3]>0))
    assert np.all((side[side_e,2]<=1e-8)|(side[side_e,3]>0))
    assert np.all((ground[earth,0]<=1e-8)|(ground[earth,1]>0))
    assert np.array_equal(np.stack((top_e|side_e,top_e,earth),axis=1),raw["physical_flags"][:,:3].astype(bool))
    positions = s[:,:2]-s[:,13:15]
    velocities = s[:,3:6]-s[:,16:19]
    distance = np.sqrt(np.einsum("ij,ij->i",positions,positions))
    speed = np.hypot(velocities[:,0],velocities[:,1])
    tilt = np.degrees(np.arccos(np.clip(1-2*(s[:,6]**2+s[:,7]**2),-1,1)))
    rpm = raw["motor_rpm"]
    assert np.min(rpm,initial=0) >= 0 and np.max(rpm,initial=0) <= meta["physical"]["max_rpm"]
    supported = top_e&(distance[1:]<=.18)&(speed[1:]<=.15)&(rpm==0).all(axis=1)
    stops = as_int_ranges(supported)
    span = int(max((b-a for a,b in stops),default=0))
    first = next(iter(np.flatnonzero(top_e|side_e)+1),None)
    first = int(first) if first is not None else None
    severe = dict(ground=bool(np.any(earth)),impact=bool(first is not None and abs(velocities[first-1,2])>.6),
                  tilt=any(b-a>=24 for a,b in as_int_ranges(tilt[1:]>60)),numerical=bool(meta["numerical_termination"]))
    qual = first is not None and bool(top_e[first-1]) and distance[first]<=.18 and speed[first-1]<=.3 and abs(velocities[first-1,2])<=.35 and tilt[first]<=15
    passed = bool(qual and span>=120 and not any(severe.values()))
    outcome = meta["original_score"]
    assert (passed,span,severe,bool(qual),first) == (outcome["success"],outcome["stable_ticks"],outcome["severe"],outcome["touchdown_valid"],meta["contact_trigger_tick"])
    original_tick = outcome["first_touch"]["tick"] if outcome["first_touch"] is not None else None
    assert original_tick == first
    if passed:
        failure = None
    elif severe["ground"] or severe["tilt"] or severe["numerical"]:
        failure = "F6"
    elif first is not None and not qual:
        failure = "F4"
    elif qual:
        failure = "F5"
    elif not np.any(raw["outer"][:,1]==1):
        failure = "F1"
    else:
        o = raw["outer"]
        failures = (o[:-1,1]==1)&(o[1:,1]==2)&((o[1:,2].astype(int)&5)!=0)
        failure = "F2" if np.any(failures) else "F3"
    assert outcome["failure"] == failure
    complete = next((int(a)+120 for a,b in stops if b-a>=120),None) if passed else None
    assert not passed or (complete <= meta["deadline_ticks"] and first <= meta["deadline_ticks"]-156)
    return dict(success=passed,contact_tick=first,stable_ticks=span,completion_tick=complete,severe=severe,
                qualifying_contact=bool(qual),failure=failure)
