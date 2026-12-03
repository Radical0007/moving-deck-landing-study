"""Portable copy of the frozen information, frequency, and recovery rules."""

import numpy as np


HZ = 240
OUTER = 20
H = np.arange(1, 13) / 12
OMEGA = 2 * np.pi * .25


class Trigger:
    def __init__(self):
        self.fresh = False
        self.interruptions = 0
        self.activation = None
        self.recovery = None

    def call(self, tick, last, age):
        fresh = last >= 0 and age <= .75
        if self.fresh and not fresh:
            self.interruptions += 1
            if self.interruptions == 2:
                self.activation = tick
        self.fresh = fresh
        if self.activation is not None and self.recovery is None and last > self.activation:
            self.recovery = int(last)
        return self.activation is not None


def selected_operator(round_id, arm, tick, landmark, recovery):
    if recovery is None or round_id == "R88":
        return "H"
    if round_id == "R91":
        return {"HARMONIC_PREVIEW":"H","MATCHED_STATE_CA_PREVIEW":"C","MATCHED_STATE_CV_PREVIEW":"V"}[arm]
    after = landmark is not None and tick > landmark
    if round_id in ("R108","R109"):
        return arm[int(after)]
    return arm[1] if after else "C"


def retention_start(round_id, arm, recovery):
    if recovery is None or (round_id == "R88" and arm == "FULL_HISTORY_SUSTAINED"):
        return None
    return recovery - 960


def first_descent(recovery, previous, actual, landmark, tick):
    return landmark is None and recovery is not None and recovery <= tick and previous != 1 and actual == 1


def forecast(coefficients, operator, h=H):
    """Original H/C/V propagation evaluated at an existing fitted state."""
    a, b, c, d = coefficients
    h = np.asarray(h)
    ts = h[:,None]
    p0, v0, a0 = a+d, b/4+OMEGA*c, -OMEGA*OMEGA*d
    if operator == "C":
        p, v = p0+ts*v0+.5*ts*ts*a0, v0+ts*a0
    elif operator == "V":
        p = p0+ts*v0
        v = np.broadcast_to(v0,p.shape)
    elif operator == "H":
        g = OMEGA*h
        X = np.column_stack((np.ones(len(h)),h/4,np.sin(g),np.cos(g)))
        V = np.column_stack((np.zeros(len(h)),np.full(len(h),.25),OMEGA*np.cos(g),-OMEGA*np.sin(g)))
        p, v = X@coefficients, V@coefficients
    else:
        raise ValueError(f"Unknown legal propagation: {operator}")
    return np.stack((p,v),axis=1)


def fit(tick, history, cutoff, fallback):
    """The common R88/R91/stage-fit design with the original numerical admission."""
    obs = np.asarray(history,dtype="<f8").reshape(-1,4)
    offset = int(np.searchsorted(obs[:,0],cutoff,side="left")) if cutoff is not None else 0
    source = obs[offset:]
    rows = np.flatnonzero((source[:,1]==1)&(source[:,0]<=tick))
    used = source[rows]
    tau = (used[:,0]-tick)/960
    design = np.column_stack((np.ones(len(tau)),tau,np.sin(2*np.pi*tau),np.cos(2*np.pi*tau)))
    b, _, rank, singular = np.linalg.lstsq(design,used[:,2:4],rcond=1e-10)
    condition = float(singular[0]/singular[-1]) if len(singular)==4 and singular[-1]>0 else np.nan
    okay = len(rows)>=8 and rank==4 and np.isfinite(condition) and condition<=10000 and np.isfinite(b).all()
    result = forecast(b,"H") if okay else fallback
    okay = okay and np.isfinite(result).all()
    detail=np.r_[1 if okay else -1,len(rows),rank,condition,rows[0] if len(rows) else -1,
                 rows[-1] if len(rows) else -1,b.ravel() if okay else np.full(8,np.nan)]
    if len(source):
        detail[4:6]+=offset
    return (result if okay else fallback), detail
