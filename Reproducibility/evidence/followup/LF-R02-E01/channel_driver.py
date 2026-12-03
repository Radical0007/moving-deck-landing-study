"""Apply the existing R110 operators at their native controller entry points."""
from importlib import import_module
import numpy as np
from landing_repro import compact, operators, score_native
from landing_repro.simulation import bind, Operations
from landing_repro.records import is_released, write_json, sha_file
from extension import storage


def channel_preview(coefficients, bits):
    """Sample only legal native previews; carry each selected component into its own MPC target slot."""
    p_source = "C" if bits[0] == "1" else "V"
    v_source = "C" if bits[1] == "1" else "V"
    position_source = operators.forecast(coefficients, p_source)
    if v_source == p_source:
        return position_source
    velocity_source = operators.forecast(coefficients, v_source)
    return np.stack((position_source[:, 0], velocity_source[:, 1]), axis=1)

def run_episode(flight, io, row, task, config):
    bits = task["method"][1:]
    if bits not in ("00", "10", "01", "11") or task["method"][0] not in ("N","L"):
        raise ValueError("Invalid channel assignment")
    round_id = "R110"
    arm = task["method"][0] + ("V" if bits[0] == "0" else "C")
    factorial = round_id in ("R110", "R111")
    staged = round_id in ("R108", "R109", "R110", "R111")
    assert all(io.seed(row, stream) == seed for stream, seed in row["seeds"].items())
    physical = import_module("physical91")
    motion = import_module("motion110")
    known = import_module("known111")
    trace = {k: [] for k in ("gate", "forecast", "regression", "operator", "drive_phase","channel_use")}
    history, count, trigger = [], Operations(), operators.Trigger()
    context = dict(bank=None, landmark=None, pending=None, last_pid=None, motion_started=None)
    phase = float(np.random.default_rng(io.seed(row, "phase")).uniform(0, 2*np.pi))
    command_residual = known.permit(arm, phase) if round_id == "R111" else None
    motor = flight.deck_command
    other_frequency = physical.motor_for_frequency(motor, row["frequency"]) if not factorial else None

    class Bank(flight.Bank):
        def ingest(self, tick, observation):
            super().ingest(tick, observation)
            context["bank"] = self
            if observation is not None:
                history.append((tick, 1, float(observation[0]), float(observation[1])))

    class MPC(flight.MPC):
        def solve(self, pos, vel, target, operations, fixture=False, future=None):
            tick = (count["outer"] - 1)*operators.OUTER
            raw = np.stack(future, axis=1)
            active = trigger.call(tick, context["bank"].last, target[4])
            landmark, recovery = context["landmark"], trigger.recovery
            selected = operators.selected_operator(round_id, arm, tick, landmark, recovery)
            used, detail, applied = raw, np.full(14, np.nan), 0
            post = landmark is not None and tick > landmark
            channel_applied = False
            if active:
                count.add("fits")
                cutoff = operators.retention_start(round_id, arm, recovery)
                used, detail = operators.fit(tick, history, cutoff, raw)
                if recovery is not None and detail[0] == 1:
                    b = detail[6:].reshape(4, 2)
                    if selected == "K":
                        assert command_residual is not None and tick > landmark
                        used = command_residual(b, tick, operators.H, landmark+operators.OUTER)
                    elif post:
                        used = channel_preview(b, bits)
                        channel_applied = True
                    else:
                        used = operators.forecast(b, selected)
                    applied = {"H": 4, "C": 1, "V": 2, "K": 3}[selected]
            if staged:
                selected_code = operators.selected_operator(round_id, arm, tick, landmark, 0)
            else:
                selected_code = selected
            trace["forecast"].append(np.stack((raw, used)))
            trace["regression"].append(detail)
            trace["channel_use"].append((tick, int(channel_applied),
                                         int(bits[0]) if channel_applied else -1,
                                         int(bits[1]) if channel_applied else -1))
            trace["operator"].append([
                tick, {"C": 0, "V": 1, "K": 2, "H": 3}[selected_code], applied,
                -1 if recovery is None else recovery, -1 if landmark is None else landmark,
            ])
            assert np.isfinite(used).all() and not fixture and operations is count
            return super().solve(pos, vel, target, operations, future=(used[:,0].copy(), used[:,1].copy()))

    class Gate(flight.Supervisor):
        def snapshot(self):
            start = -1 if self.eligible_from is None else self.eligible_from
            return self.state, self.zref, self.zvel, self.hold_ticks, start

        def choose(self, tick, pos, vel, target):
            before = self.snapshot()
            result = super().choose(tick, pos, vel, target)
            after = self.snapshot()
            trace["gate"].append((tick, *before, *after, self.reason, int(tick >= 720 and self.reason == 0)))
            if staged and operators.first_descent(trigger.recovery, before[0], after[0], context["landmark"], tick):
                assert context["pending"] is None
                context["pending"] = tick
            return result

    class PID(flight.FeedforwardPID):
        def computeControl(self, *args, **kwargs):
            context["last_pid"] = count["phys"]
            count.add("inner")
            return super().computeControl(*args, **kwargs)

    class World(flight.PhysicalDeck):
        def step(self, *args):
            result = super().step(*args)
            if context["pending"] is not None:
                assert context["landmark"] is None and context["last_pid"] == context["pending"]
                context["landmark"], context["pending"] = context["pending"], None
            return result

    def drive(tick, kind, drive_phase):
        if not factorial:
            return other_frequency(tick, kind, drive_phase)
        landmark = context["landmark"]
        if landmark is not None and context["motion_started"] is None:
            first = landmark + operators.OUTER
            if tick >= first and (count["outer"]-1)*operators.OUTER >= first:
                assert tick == first
                context["motion_started"] = first
        value, shifted, rate = motion.motor_value(motor, tick, kind, drive_phase, arm[0], context["motion_started"])
        trace["drive_phase"].append((shifted, rate))
        return value

    def pack(path, **raw):
        context["raw"] = raw
        return path

    def save(path, meta):
        raw = context.pop("raw")
        stored = storage.compact(raw)
        stored.update(contacts=raw["contacts"], physical=raw["physical"], motors=raw["motors"],
                      measurements=raw["measurements"], solver_outer=raw["outer"], contact_witnesses=compact.contact_projection(raw, meta),
                      inner=raw["inner"], outer=raw["outer"][:,:22],
                      kalman=raw["kalman"], bank=raw["bank"])
        stored.update({key: np.asarray(value) for key, value in trace.items() if value})
        meta.update(deadline_ticks=config["ticks"], config=config, original_score=score_native.score(raw, meta), latch_tick=context["landmark"],
                    motion_started=context["motion_started"], factorial=task["method"], original_position_code=arm,
                    K_authority=False, round="LF-R02-E01", policy_design=round_id, operations=dict(count))
        native_path = io.savez(path.with_suffix(".npz"), **stored)
        meta["raw_sha256"] = sha_file(native_path)
        write_json(path, meta)
        score = storage.scorer(stored, meta)
        return {**task, "round": "C3_extension", "score": score,
                "config": config["id"],
                "raw_path": "raw/"+native_path.name, "raw_sha256": meta["raw_sha256"]}

    with bind(flight, dict(Bank=Bank, MPC=MPC, Supervisor=Gate, FeedforwardPID=PID, PhysicalDeck=World,
                           observe_allowed=is_released, deck_command=drive, savez=pack, save=save,
                           sha=lambda path: "IN_MEMORY")):
        _, score = flight.one_episode(row, task["contract"], io.PRIMARY, task["case_id"], count)
    return score


