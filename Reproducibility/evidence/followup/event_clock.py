"""Reconstruct the causal scoring clock from saved contact, state and rotor records."""
import numpy as np


def intervals(mask):
    changes = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return list(zip(changes[::2].tolist(), changes[1::2].tolist()))


def first_tick(mask, offset=0):
    hits = np.flatnonzero(mask)
    return int(hits[0]) + offset if hits.size else None


def occurred(tick, cutoff):
    return tick is not None and tick <= cutoff


class EventClock:
    def __init__(self, raw, meta):
        state, phy, rpm = raw["states"], raw["physical"], raw["motor_rpm"]
        self.n = int(meta["steps"])
        if state.shape != (self.n+1, 19) or rpm.shape != (self.n, 4):
            raise ValueError("Invalid state/RPM clocks")
        if not np.array_equal(phy[:, 0], np.arange(1, self.n+1)):
            raise ValueError("Invalid post-step physical clock")
        self.td, self.tb = meta["latch_tick"], meta["motion_started"]
        self.ended_early = bool(meta["numerical_termination"])
        if self.n != meta["deadline_ticks"] and not self.ended_early:
            raise ValueError("Undocumented termination")
        witnesses = raw["contact_witnesses"]
        top = np.isfinite(witnesses[:, 0])
        side = np.isfinite(witnesses[:, 4])
        earth = np.isfinite(witnesses[:, 8])
        if not np.array_equal(np.column_stack((top | side, top, earth)), phy[:, 2:5] > 0):
            raise ValueError("Geometry witness and physical contact disagree")
        distance = np.linalg.norm(state[:, :2] - state[:, 13:15], axis=1)
        relative = state[:, 3:6] - state[:, 16:19]
        speed = np.linalg.norm(relative[:, :2], axis=1)
        tilt = np.degrees(np.arccos(np.clip(1.-2.*np.sum(state[:, 6:8]**2, axis=1), -1., 1.)))
        self.contact = first_tick(top | side, 1)
        c = self.contact
        self.qualified = bool(c is not None and top[c-1] and distance[c] <= .18 and
                              speed[c-1] <= .30 and abs(relative[c-1, 2]) <= .35 and tilt[c] <= 15.)
        zero_command = (rpm == 0.).all(axis=1)
        self.first_zero_command = first_tick(zero_command)
        self.zero_after_contact = first_tick(zero_command[c:], c) if c is not None else None
        self.support_runs = intervals(top & (distance[1:] <= .18) & (speed[1:] <= .15) & zero_command)
        self.support_start = next((a+1 for a,b in self.support_runs if b-a >= 120), None)
        self.support_complete = next((a+120 for a,b in self.support_runs if b-a >= 120), None)
        self.valid_support_first = self.support_complete if self.qualified else None
        self.severe_at = {
            "ground": first_tick(earth, 1),
            "impact": c if c is not None and abs(relative[c-1, 2]) > .6 else None,
            "tilt": next((a+24 for a,b in intervals(tilt[1:] > 60.) if b-a >= 24), None),
            "numerical": self.n if self.ended_early else None,
        }
        self.first_severe = min((t for t in self.severe_at.values() if t is not None), default=None)
        gate = raw["gate"]
        self.descent = gate[(gate[:, 1] != 1) & (gate[:, 6] == 1), 0].astype(int).tolist()
        self.exits = [{"tick": int(row[0]), "reason": int(row[-2])}
                      for row in gate[(gate[:, 1] == 1) & (gate[:, 6] == 2)]]

    def prefix_success(self, cutoff):
        if cutoff > self.n:
            raise ValueError("Unobserved physical prefix")
        return int(occurred(self.valid_support_first, cutoff) and not occurred(self.first_severe, cutoff))

    def score(self, cutoff):
        success = self.prefix_success(cutoff)
        c = self.contact if occurred(self.contact, cutoff) else None
        qualified = bool(c is not None and self.qualified)
        severe = {k: occurred(v, cutoff) for k,v in self.severe_at.items()}
        stable = max((min(b, cutoff)-a for a,b in self.support_runs if a < cutoff), default=0)
        if success:
            failure = None
        elif severe["ground"] or severe["tilt"] or severe["numerical"]:
            failure = "F6"
        elif c is not None and not qualified:
            failure = "F4"
        elif qualified:
            failure = "F5"
        elif not any(t < cutoff for t in self.descent):
            failure = "F1"
        elif any(e["tick"] < cutoff and e["reason"] & 5 for e in self.exits):
            failure = "F2"
        else:
            failure = "F3"
        return dict(success=bool(success), contact_tick=c, stable_ticks=stable,
                    completion_tick=self.support_complete if success else None, severe=severe,
                    qualifying_contact=qualified, failure=failure)

    def sweep(self, ticks):
        if ticks[-1] > self.n:
            raise ValueError("Cannot extend a short run")
        if self.valid_support_first is None:
            return np.zeros(len(ticks), dtype=np.int8)
        out = ticks >= self.valid_support_first
        if self.first_severe is not None:
            out &= ticks < self.first_severe
        return out.astype(np.int8)

    def clocks(self):
        return dict(tD=self.td, tB=self.tb, first_contact=self.contact,
                    qualified=self.qualified, first_zero_rpm_command=self.first_zero_command,
                    first_zero_rpm_command_after_contact=self.zero_after_contact,
                    stable_run_first_state=self.support_start, stable_120=self.support_complete,
                    first_severe_by_type=self.severe_at, descent_entries=self.descent, exits=self.exits)
