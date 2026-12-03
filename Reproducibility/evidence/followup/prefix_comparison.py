"""Match saved scientific arrays on their physical clocks with exact values and NaN masks."""
import numpy as np


def recorded_fields(a, cutoff):
    commands = np.arange(cutoff)
    states = np.arange(cutoff+1)
    obs = a["measurements"][:, 0].astype(int)
    outer = a["outer"][:, 0].astype(int)
    inner = a["inner"][:, 0].astype(int)
    contacts = a["contacts"][:, 0].astype(int)
    def on_clock(value, times):
        before = times < cutoff
        return times[before], value[before]
    s = a["states"][:cutoff+1]
    f = {
        "input.platform_command": (commands, a["physical_speed"][:cutoff]),
        "input.drive_phase": (commands, a["drive_phase"][:cutoff]),
        "input.potential_noise": on_clock(a["noise"], obs),
        "input.measurements_release_index": on_clock(a["measurements"], obs),
        "estimate.kalman_moments": on_clock(a["kalman"], obs),
        "estimate.mode_bank": on_clock(a["bank"], obs),
        "estimate.admitted_fit": on_clock(a["regression"], outer),
        "estimate.operator_history": on_clock(a["operator"], outer),
        "estimate.base_and_applied_preview": on_clock(a["forecast"], outer),
        "control.outer_target_solver": on_clock(a["outer"], outer),
        "control.inner_requested_applied": on_clock(a["inner"], inner),
        "control.applied_rpm": (commands, a["motor_rpm"][:cutoff]),
        "physical.aircraft_6dof": (states, s[:, :13]),
        "physical.platform_pose_velocity": (states, s[:, 13:19]),
        "supervision.gate_before_after": on_clock(a["gate"], outer),
        "supervision.contact_flags_state": (commands+1, a["physical_flags"][:cutoff]),
        "supervision.contact_geometry": (commands+1, a["contact_witnesses"][:cutoff]),
        "supervision.native_contact_events": (contacts[contacts <= cutoff], a["contacts"][contacts <= cutoff]),
    }
    return f


def numerical_difference(left, right):
    if left.size == 0:
        return 0.
    both_finite = np.isfinite(left) & np.isfinite(right)
    if np.any(both_finite):
        return float(np.max(np.abs(left[both_finite].astype(float) - right[both_finite].astype(float))))
    return None


def compare_series(left, right):
    ta, a = left
    tb, b = right
    info = dict(rows_a=len(ta), rows_b=len(tb), first_difference_tick=None, max_abs_difference=0.,
                same_shape=a.shape == b.shape, same_dtype=a.dtype == b.dtype, same_clock=True,
                missingness_difference=False)
    n = min(len(ta), len(tb))
    clock_diff = np.flatnonzero(ta[:n] != tb[:n])
    if clock_diff.size or len(ta) != len(tb):
        j = int(clock_diff[0]) if clock_diff.size else n
        tick = min(int(k[j]) for k in (ta,tb) if j < len(k))
        info.update(same_clock=False, first_difference_tick=tick, max_abs_difference=None)
    if a.shape[1:] != b.shape[1:] or a.dtype != b.dtype:
        info["first_difference_tick"] = 0
        info["max_abs_difference"] = None
        return info
    before = int(clock_diff[0]) if clock_diff.size else n
    x,y = a[:before], b[:before]
    if not np.array_equal(x,y, equal_nan=True):
        same = (x == y) | (np.isnan(x) & np.isnan(y))
        wrong = ~np.all(same.reshape(before,-1), axis=1)
        first = int(ta[np.flatnonzero(wrong)[0]])
        if info["first_difference_tick"] is None or first < info["first_difference_tick"]:
            info["first_difference_tick"] = first
        info["missingness_difference"] = bool(np.any(np.isnan(x) != np.isnan(y)))
        if info["same_clock"]:
            info["max_abs_difference"] = numerical_difference(x,y)
    return info


def compare_records(a, b, ma, mb, cutoff):
    saved_end = min(cutoff, int(ma["steps"]), int(mb["steps"]))
    left, right = recorded_fields(a,saved_end), recorded_fields(b,saved_end)
    checks = {key:compare_series(value, right[key]) for key,value in left.items()}
    for key in ("latch_tick","motion_started","contact_trigger_tick"):
        def visible(m):
            t=m[key]
            # A contact is attributed to the step-after state, a scheduled intervention to an issued command.
            return t if t is not None and (t <= saved_end if key == "contact_trigger_tick" else t < saved_end) else None
        x,y = visible(ma), visible(mb)
        checks["supervision."+key] = dict(rows_a=int(x is not None), rows_b=int(y is not None),
                                           first_difference_tick=None if x == y else min(v for v in (x,y) if v is not None),
                                           max_abs_difference=0 if x == y else abs(x-y) if x is not None and y is not None else None)
    first = {}
    for group in ("input","estimate","control","physical","supervision"):
        diffs = [v["first_difference_tick"] for k,v in checks.items() if k.startswith(group+".") and v["first_difference_tick"] is not None]
        first[group] = min(diffs,default=None)
    if saved_end != cutoff:
        label = "INCOMPATIBLE_TERMINATION_OR_CENSORING"
    elif first["physical"] is not None or first["supervision"] is not None:
        label = "ACTUAL_PHYSICAL_OR_SUPERVISOR_DIVERGENCE"
    elif first["input"] is not None or first["control"] is not None:
        label = "ACTUAL_INPUT_OR_CONTROL_DIVERGENCE"
    elif first["estimate"] is not None:
        label = "RECORDED_NUMERICAL_PREFIX_DIFFERENCE"
    else:
        label = "EXACT_RECORDED_PREFIX_MATCH"
    return dict(label=label,common_end_tick=saved_end,first_by_group=first,fields=checks)
