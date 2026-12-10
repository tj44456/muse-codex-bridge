"""Exact, bounded, CPU-only anytime demonstration. No external or device actions.

The fixed objective is synthetic brightness calibration. A checkpoint's hash
detects accidental corruption; it is not an authentication signature. Loading
also independently replays the deterministic algorithm and checks every score.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

VERSION = 1
MAX_EVALUATIONS = 128
MAX_NEW_EVALUATIONS = 32
MAX_CHECKPOINT_BYTES = 1_048_576
CALCULATION_ID = "synthetic-brightness-piyavskii-shubert-v1"
INPUT = {
    "domain": ["0/1", "1/1"], "brightnesses": ["1/2", "1/1"],
    "targets": ["2/5", "1/2"], "lipschitz": "1/1",
    "objective": "maximum_absolute_error", "tie_break": "smallest_next_gain",
}
BODY_KEYS = {"version", "calculation_id", "input", "input_sha256", "job_key",
             "revision", "evaluation_count", "evaluated"}


class CalculationError(ValueError):
    """An invalid request or checkpoint; no potentially damaged state is used."""


class CheckpointBusy(CalculationError):
    """Another cooperating process owns the checkpoint. Retry later unchanged."""


class CheckpointConflict(CalculationError):
    """A supplied revision or input differs; no previous work is overwritten."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


INPUT_CANONICAL = canonical(INPUT)
INPUT_SHA256 = hashlib.sha256(INPUT_CANONICAL).hexdigest()


def qstr(value):
    return f"{value.numerator}/{value.denominator}"


def _fraction(value):
    if type(value) is not str or len(value) > 2048 or not re.fullmatch(r"-?(?:0|[1-9][0-9]*)/[1-9][0-9]*", value):
        raise CalculationError("Expected a canonical exact fraction string.")
    number = Fraction(value)
    if qstr(number) != value:
        raise CalculationError("Fraction is not in canonical reduced form.")
    return number


def _int(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise CalculationError(f"{name} must be an integer from {low} through {high}.")
    return value


def _job_key(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise CalculationError("job_key must be 1..96 ASCII letters, digits, underscore, dot or hyphen.")
    return value


def _tolerance(value):
    if isinstance(value, Fraction):
        value = qstr(value)
    if type(value) is not str or len(value) > 128 or not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|[0-9]+/[1-9][0-9]*)", value):
        raise CalculationError("tolerance must be a nonnegative exact decimal or fraction string.")
    number = Fraction(value)
    if not 0 <= number <= 1:
        raise CalculationError("tolerance must be between zero and one.")
    return number


def brightness_error(gain):
    """Fixed objective: accepts Fraction only, within the documented domain."""
    if not isinstance(gain, Fraction) or not 0 <= gain <= 1:
        raise CalculationError("gain must be an exact Fraction in [0, 1].")
    return max(abs(gain / 2 - Fraction(2, 5)), abs(gain - Fraction(1, 2)))


def _intervals(points):
    ordered = sorted(points)
    return [((fa + fb - (b - a)) / 2, (a + b + fa - fb) / 2)
            for (a, fa), (b, fb) in zip(ordered, ordered[1:])]


def _bounds(points):
    gain, upper = min(points, key=lambda item: (item[1], item[0]))
    lower = max(Fraction(0), min(bound for bound, _ in _intervals(points)))
    if not 0 <= lower <= upper:
        raise CalculationError("Invalid certificate bounds.")
    return gain, upper, lower


def _next_point(points):
    _, gain = min(_intervals(points))
    if gain in {p[0] for p in points}:
        raise CalculationError("The next evaluation repeats a point; no extra evidence was counted.")
    return gain, brightness_error(gain)


def _body(points, job_key):
    return {
        "version": VERSION, "calculation_id": CALCULATION_ID,
        "input": json.loads(INPUT_CANONICAL), "input_sha256": INPUT_SHA256, "job_key": job_key,
        "revision": len(points), "evaluation_count": len(points),
        "evaluated": [{"gain": qstr(g), "error": qstr(e)} for g, e in points],
    }


def _no_duplicate_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise CalculationError("Duplicate JSON key.")
        result[key] = value
    return result


def _decode(raw):
    if len(raw) > MAX_CHECKPOINT_BYTES:
        raise CalculationError("Checkpoint exceeds the size limit.")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys,
                         parse_constant=lambda _: (_ for _ in ()).throw(CalculationError("Nonfinite JSON number.")))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise CalculationError("Checkpoint JSON is damaged or unsupported.") from exc
    if type(obj) is not dict or set(obj) != {"body", "sha256"}:
        raise CalculationError("Checkpoint envelope differs from its schema.")
    body = obj["body"]
    if type(body) is not dict or set(body) != BODY_KEYS:
        raise CalculationError("Checkpoint body differs from its schema.")
    if type(obj["sha256"]) is not str or obj["sha256"] != digest(body):
        raise CalculationError("Checkpoint checksum mismatch.")
    if type(body["version"]) is not int or body["version"] != VERSION or body["calculation_id"] != CALCULATION_ID:
        raise CalculationError("Checkpoint algorithm/version mismatch.")
    if canonical(body["input"]) != INPUT_CANONICAL or body["input_sha256"] != INPUT_SHA256:
        raise CheckpointConflict("Checkpoint belongs to a different input.")
    _job_key(body["job_key"])
    count = _int(body["evaluation_count"], 2, MAX_EVALUATIONS, "evaluation_count")
    if type(body["revision"]) is not int or body["revision"] != count:
        raise CalculationError("Checkpoint revision differs from its evaluation count.")
    rows = body["evaluated"]
    if type(rows) is not list or len(rows) != count:
        raise CalculationError("Checkpoint evaluation list differs from its count.")
    points = []
    for index, row in enumerate(rows):
        if type(row) is not dict or set(row) != {"gain", "error"}:
            raise CalculationError("Invalid checkpoint evaluation schema.")
        point = (_fraction(row["gain"]), _fraction(row["error"]))
        expected = ((Fraction(index), brightness_error(Fraction(index)))
                    if index < 2 else _next_point(points))
        if point != expected:
            raise CalculationError("Checkpoint does not match deterministic replay and its exact objective.")
        points.append(point)
    _bounds(points)
    return body, points


def _reject_link(path):
    # Reparse points include Windows directory junctions, which is_symlink misses.
    for item in (path, *path.parents):
        if item.exists() or item.is_symlink():
            info = item.lstat()
            if item.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                raise CalculationError("Checkpoint paths may not traverse symlinks or reparse points.")


def _read(path):
    _reject_link(path)
    with path.open("rb") as stream:
        return stream.read(MAX_CHECKPOINT_BYTES + 1)


@contextmanager
def _lock(path):
    lock_path = path.with_name(path.name + ".lock")
    _reject_link(lock_path)
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if os.fstat(descriptor).st_size == 0:
            os.write(descriptor, b"0")
        os.lseek(descriptor, 0, os.SEEK_SET)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise CheckpointBusy("Checkpoint is in use; no work was accepted or replaced.") from exc
        try:
            yield
        finally:
            os.lseek(descriptor, 0, os.SEEK_SET)
            if os.name == "nt":
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def _atomic_save(path, body, previous):
    _reject_link(path)
    current = _read(path) if path.exists() else None
    if current != previous:
        raise CheckpointConflict("Checkpoint changed outside the locked operation; nothing overwritten.")
    raw = canonical({"body": body, "sha256": digest(body)}) + b"\n"
    if len(raw) > MAX_CHECKPOINT_BYTES:
        raise CalculationError("Checkpoint exceeds the size limit.")
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name + ".pending-", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if (_read(path) if path.exists() else None) != previous:
            raise CheckpointConflict("Checkpoint changed before commit; nothing overwritten.")
        os.replace(temporary, path)
        # Directory fsync is supported on POSIX. Windows flushes the file before
        # atomic replacement, but a sudden hardware/power failure is not a proof
        # of physical persistence; a damaged file is rejected on the next load.
        if os.name != "nt":
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if temporary.exists():
            temporary.unlink()
    return raw


def independent_optimum():
    """Different method: enumerate intersections of the four affine errors."""
    lines = [(Fraction(1, 2), Fraction(-2, 5)), (Fraction(-1, 2), Fraction(2, 5)),
             (Fraction(1), Fraction(-1, 2)), (Fraction(-1), Fraction(1, 2))]
    candidates = {Fraction(0), Fraction(1)}
    for i, (slope, intercept) in enumerate(lines):
        for other_slope, other_intercept in lines[i + 1:]:
            if slope != other_slope:
                x = (other_intercept - intercept) / (slope - other_slope)
                if 0 <= x <= 1:
                    candidates.add(x)
    gain, error = min(((x, max(a*x+b for a, b in lines)) for x in candidates), key=lambda item: (item[1], item[0]))
    return {"method": "exact_affine_envelope_intersections", "gain": qstr(gain), "error": qstr(error),
            "candidate_count": len(candidates), "all_affine_slopes_at_most_lipschitz": all(abs(a) <= 1 for a, _ in lines)}


def _report(points, job_key, new_count, reason, before):
    gain, upper, lower = _bounds(points)
    check = independent_optimum()
    optimum = Fraction(check["error"])
    if not lower <= optimum <= upper:
        raise CalculationError("Independent optimum is outside certificate bounds.")
    body = _body(points, job_key)
    old_upper, old_gap = (before if before is not None else (upper, upper-lower))
    return {
        "calculation_id": CALCULATION_ID, "job_key": job_key, "status": "computed",
        "scope": "synthetic_cpu_demonstration", "application_status": "not_applied_to_a_device",
        "stop_reason": reason, "evaluation_count": len(points), "new_evaluations": new_count,
        "revision": len(points), "best_gain": qstr(gain), "best_error": qstr(upper),
        "lower_bound": qstr(lower), "certified_gap": qstr(upper-lower),
        "strict_best_error_improvement_this_call": upper < old_upper,
        "strict_gap_improvement_this_call": upper-lower < old_gap,
        "observation_count": 0, "independent_check": {**check, "bound_contains_optimum": True},
        "assumptions": ["Fixed synthetic two-patch objective, domain [0,1], valid Lipschitz bound 1.",
                        "No display measurements, hardware control, learned weights or external services."],
        "evaluated": body["evaluated"], "checkpoint_body_sha256": digest(body),
        "checkpoint_state": {"body": body, "sha256": digest(body)},
    }


def inspect_checkpoint(checkpoint_path, *, job_key=None):
    """Read and fully validate without changing the file or counting new work."""
    body, points = _decode(_read(Path(checkpoint_path)))
    if job_key is not None and _job_key(job_key) != body["job_key"]:
        raise CheckpointConflict("Checkpoint belongs to a different job.")
    return _report(points, body["job_key"], 0, "inspection_only", None)


def run_brightness(max_evaluations, *, checkpoint_path=None, tolerance="0", job_key="brightness-demo",
                   max_new_evaluations=MAX_NEW_EVALUATIONS, time_budget_seconds=2,
                   expected_revision=None, checkpoint_state=None):
    """Advance deterministically, checkpointing each distinct evaluation.

    max_evaluations is a TOTAL target (2..128), not an increment. A duplicate
    call targeting an already completed budget produces zero new evidence.
    max_new_evaluations (2..32) and time_budget_seconds (0.01..5) bound a slice.
    Use the same checkpoint/job_key to resume. expected_revision is optional
    compare-and-swap protection (0 means the checkpoint must not exist).
    """
    target = _int(max_evaluations, 2, MAX_EVALUATIONS, "max_evaluations")
    limit = _int(max_new_evaluations, 2, MAX_NEW_EVALUATIONS, "max_new_evaluations")
    _job_key(job_key)
    tolerance = _tolerance(tolerance)
    if time_budget_seconds is None and checkpoint_path is not None:
        raise CalculationError("A persisted run requires a finite time budget.")
    if time_budget_seconds is not None and (type(time_budget_seconds) not in (int, float) or not 0.01 <= time_budget_seconds <= 5):
        raise CalculationError("time_budget_seconds must be finite and between 0.01 and 5.")
    if expected_revision is not None:
        _int(expected_revision, 0, MAX_EVALUATIONS, "expected_revision")
    if checkpoint_path is None and expected_revision is not None:
        raise CalculationError("expected_revision requires a checkpoint path.")
    if checkpoint_state is not None and checkpoint_path is not None:
        raise CalculationError("Provide either a pure checkpoint state or a checkpoint path, not both.")
    supplied_raw = None
    if checkpoint_state is not None:
        try:
            supplied_raw = canonical(checkpoint_state)
        except (TypeError, ValueError, RecursionError) as exc:
            raise CalculationError("Unsupported checkpoint state.") from exc
        _decode(supplied_raw)

    def advance(path=None):
        started = time.monotonic() if time_budget_seconds is not None else None
        previous = (_read(path) if path is not None and path.exists() else supplied_raw)
        if previous is not None:
            saved, points = _decode(previous)
            if saved["job_key"] != job_key:
                raise CheckpointConflict("Checkpoint belongs to a different job.")
            if expected_revision is not None and expected_revision != saved["revision"]:
                raise CheckpointConflict("Checkpoint revision changed; inspect it before advancing.")
            _, old_upper, old_lower = _bounds(points)
            before = old_upper, old_upper-old_lower
            new_count = 0
        else:
            if expected_revision not in (None, 0):
                raise CheckpointConflict("Expected an existing checkpoint, but none exists.")
            points = [(Fraction(0), brightness_error(Fraction(0))), (Fraction(1), brightness_error(Fraction(1)))]
            new_count = 2
            _, initial_upper, initial_lower = _bounds(points)
            before = initial_upper, initial_upper-initial_lower
            if path is not None:
                previous = _atomic_save(path, _body(points, job_key), previous)
        if len(points) > target:
            reason = "target_already_exceeded_no_rewind"
        else:
            while True:
                _, upper, lower = _bounds(points)
                if upper-lower <= tolerance:
                    reason = "certified_tolerance"
                    break
                if len(points) >= target:
                    reason = "total_evaluation_budget"
                    break
                if new_count >= limit:
                    reason = "slice_evaluation_budget"
                    break
                if time_budget_seconds is not None and time.monotonic()-started >= time_budget_seconds:
                    reason = "slice_time_budget"
                    break
                points.append(_next_point(points))
                new_count += 1
                if path is not None:
                    previous = _atomic_save(path, _body(points, job_key), previous)
        return _report(points, job_key, new_count, reason, before)

    if checkpoint_path is None:
        return advance()
    path = Path(checkpoint_path).absolute()
    if not path.parent.is_dir():
        raise CalculationError("Checkpoint parent directory must already exist.")
    _reject_link(path)
    with _lock(path):
        return advance(path)


def evaluate_brightness(max_evaluations, *, tolerance="0", input_state=None,
                        job_key="brightness-demo", max_new_evaluations=MAX_NEW_EVALUATIONS):
    """Pure in-memory entry point: cannot read or write files or make requests.

    input_state is the exact checkpoint_state envelope from a prior response;
    unknown keys, altered input, noncanonical fractions, scores and histories
    are rejected, even if someone recomputed the checksum. A repeated TOTAL
    budget does not add evaluations or observations. This pure entry point is
    deterministic and uses no clock; a call computes at most 32 new evaluations.
    """
    return run_brightness(max_evaluations, tolerance=tolerance, job_key=job_key,
                          checkpoint_state=input_state, max_new_evaluations=max_new_evaluations,
                          time_budget_seconds=None)


def validate_state(state, *, job_key=None):
    """Return a fresh, fully validated checkpoint envelope; no file access."""
    try:
        raw = canonical(state)
    except (TypeError, ValueError, RecursionError) as exc:
        raise CalculationError("Unsupported checkpoint state.") from exc
    body, points = _decode(raw)
    if job_key is not None and _job_key(job_key) != body["job_key"]:
        raise CheckpointConflict("Checkpoint belongs to a different job.")
    clean = _body(points, body["job_key"])
    return {"body": clean, "sha256": digest(clean)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--evaluations", type=int, required=True)
    run.add_argument("--checkpoint")
    run.add_argument("--job-key", default="brightness-demo")
    run.add_argument("--tolerance", default="0")
    run.add_argument("--max-new-evaluations", type=int, default=MAX_NEW_EVALUATIONS)
    run.add_argument("--time-budget-seconds", type=float, default=2)
    run.add_argument("--expected-revision", type=int)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("checkpoint")
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            result = inspect_checkpoint(args.checkpoint)
        else:
            result = run_brightness(args.evaluations, checkpoint_path=args.checkpoint,
                tolerance=args.tolerance, job_key=args.job_key, max_new_evaluations=args.max_new_evaluations,
                time_budget_seconds=args.time_budget_seconds, expected_revision=args.expected_revision)
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (CalculationError, OSError) as exc:
        print(json.dumps({"status": "rejected", "error_type": type(exc).__name__, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
