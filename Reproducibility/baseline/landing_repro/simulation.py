"""Local reproduction driver for the admitted Bullet loop and frozen historical arms."""

from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from importlib import import_module
from pathlib import Path
import time

import numpy as np

from . import compact, operators, runtime, score_archive, score_native
from .records import archived_trials, checked_rosters, is_released, sha_file, write_json


class Operations(Counter):
    def add(self, key, amount=1):
        self[key] += amount


@contextmanager
def bind(module, replacements):
    original = {name: getattr(module, name) for name in replacements}
    try:
        for name, value in replacements.items():
            setattr(module, name, value)
        yield
    finally:
        for name, value in original.items():
            setattr(module, name, value)


def select(round_id, case=None):
    plans = checked_rosters()
    selected = []
    for key, plan in plans.items():
        if round_id not in ("all", key):
            continue
        base = {item["fixed_seed"]: item for item in plan["identities"]}
        selected.extend((key, plan["namespace"], base[task["base"]], task)
                        for task in plan["tasks"] if case is None or case == task["case_id"])
    if not selected:
        raise ValueError("Case is absent from the selected frozen round(s).")
    return selected


def reproduce_episode(flight, io, key, row, task, expected):
    round_id, arm = key, task["method"]
    factorial = round_id in ("R110", "R111")
    staged = round_id in ("R108", "R109", "R110", "R111")
    assert all(io.seed(row, stream) == seed for stream, seed in row["seeds"].items())
    physical = import_module("physical91")
    motion = import_module("motion110")
    known = import_module("known111")
    trace = {k: [] for k in ("gate", "forecast", "regression", "operator", "drive_phase")}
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
            if active:
                count.add("fits")
                cutoff = operators.retention_start(round_id, arm, recovery)
                used, detail = operators.fit(tick, history, cutoff, raw)
                if recovery is not None and detail[0] == 1:
                    b = detail[6:].reshape(4, 2)
                    if selected == "K":
                        assert command_residual is not None and tick > landmark
                        used = command_residual(b, tick, operators.H, landmark+operators.OUTER)
                    else:
                        used = operators.forecast(b, selected)
                    applied = {"H": 4, "C": 1, "V": 2, "K": 3}[selected]
            if staged:
                selected_code = operators.selected_operator(round_id, arm, tick, landmark, 0)
            else:
                selected_code = selected
            trace["forecast"].append(np.stack((raw, used)))
            trace["regression"].append(detail)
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
        stored = compact.compact(raw)
        stored.update(contact_witnesses=compact.contact_projection(raw, meta),
                      inner=raw["inner"], outer=raw["outer"][:,:22],
                      kalman=raw["kalman"], bank=raw["bank"])
        stored.update({key: np.asarray(value) for key, value in trace.items() if value})
        meta.update(original_score=score_native.score(raw, meta), latch_tick=context["landmark"],
                    motion_started=context["motion_started"], factorial=arm,
                    K_authority=command_residual is not None, round=round_id, operations=dict(count))
        native_path = io.savez(path.with_suffix(".npz"), **stored)
        meta["raw_sha256"] = sha_file(native_path)
        write_json(path, meta)
        score = score_archive.scorer(stored, meta)
        return {**task, "round": round_id, "expected_score": score,
                "matches_archived_score": score == expected,
                "raw_path": "raw/"+native_path.name, "raw_sha256": meta["raw_sha256"]}

    with bind(flight, dict(Bank=Bank, MPC=MPC, Supervisor=Gate, FeedforwardPID=PID, PhysicalDeck=World,
                           observe_allowed=is_released, deck_command=drive, savez=pack, save=save,
                           sha=lambda path: "IN_MEMORY")):
        _, score = flight.one_episode(row, task["contract"], io.PRIMARY, task["case_id"], count)
    return score


def run(round_id, case, out, assets, wall_minutes):
    tasks = select(round_id, case)
    expected = {r["case_id"]: r["expected_score"] for r in archived_trials()}
    destination = Path(out).resolve()
    flight, env = runtime.load(assets)
    io = import_module("io8")
    deadline = datetime.now(timezone.utc) + timedelta(minutes=wall_minutes)
    destination.mkdir(parents=True, exist_ok=False)
    for name in ("raw", "ledger", "tmp"):
        (destination/name).mkdir()
    write_json(destination/"run.json", dict(hard_utc=deadline.isoformat(), intended=len(tasks),
               source="portable historical reproduction", round=round_id, case=case, environment=env))
    records = []
    status = "COMPLETE"
    cpu, wall = time.process_time(), time.perf_counter()
    try:
        with bind(io, dict(ROOT=destination, AUTH=destination/"run.json")), bind(flight, dict(ROOT=destination)):
            for key, namespace, row, task in tasks:
                if datetime.now(timezone.utc) >= deadline:
                    status = "WALL_LIMIT_BEFORE_NEXT_EPISODE"
                    break
                with bind(io, dict(NS=namespace)):
                    result = reproduce_episode(flight, io, key, row, task, expected[task["case_id"]])
                records.append(result)
                io.append(destination/"ledger"/"scores.jsonl", result)
    except KeyboardInterrupt:
        status = "INTERRUPTED"
        raise
    except Exception:
        status = "FAILED"
        raise
    finally:
        write_json(destination/"summary.json", dict(status=status, planned=len(tasks), completed=len(records),
                   exact_archived_score_matches=sum(r["matches_archived_score"] for r in records),
                   measured_process_CPU_seconds=time.process_time()-cpu, measured_wall_seconds=time.perf_counter()-wall,
                   new_trial_scores=records))
    return destination/"summary.json"
