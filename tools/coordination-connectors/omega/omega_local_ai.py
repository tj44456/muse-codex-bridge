"""Real local-model draft requests with optional bounded public-web research.

No original Omega script is imported or executed. Generated text stays an
unverified draft under the existing Kiosk permissions, epoch and storage limits.
"""
from __future__ import annotations

import argparse
import json
import math
import queue
import re
import sys
import threading
import time

from omega_execution_kiosk import KioskError, generation

DEFAULT_SOURCE = "generation-wishes-request-20261118"
MAX_OFFSET = 2**53 - 1
CONTROLS = frozenset({"status", "pause", "resume", "cancel"})
SOURCE_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
JOB_ID = re.compile(r"[a-f0-9]{32}")
WAIT_STOP = frozenset({"completed", "draft_unverified", "cancelled", "failed", "interrupted", "paused"})
WEB_MODES = frozenset({"off", "auto", "search", "fetch"})
CALCULATION_STATES = frozenset({"calculation_verified", "calculation_not_verified", "needs_inputs"})
WAIT_STOP = WAIT_STOP | CALCULATION_STATES
CALCULATION_MODES = frozenset({"off", "auto"})


def calculation_intent(goal):
    """Recognize explicit current-user mathematical requests, never source text.

    This only chooses a constrained proposal mode. It supplies no numbers,
    units or authority: the model may report missing inputs instead of a task.
    """
    if type(goal) is not str:
        return False
    return re.match(r"\s*(?:(?:please|can you|could you|would you)\s+)?"
                    r"(?:calculate|compute|solve|evaluate|convert|optimise|optimize)\b|"
                    r"\s*(?:please\s+)?(?:find|search for)\s+(?:the\s+)?(?:perfect numbers?|polynomial candidates?)\b",
                    goal, re.IGNORECASE) is not None


def _job_id(value):
    if type(value) is not str or JOB_ID.fullmatch(value) is None:
        raise KioskError("Use the actual returned 32-character lowercase job ID")
    return value


def start(goal, *, source=DEFAULT_SOURCE, offset=0, limit=4000, web_mode="auto", calculation_mode="auto", web_goal=None):
    """Submit one finite draft or explicitly requested calculation proposal.

    Calculation proposals are closed mathematical data checked by Ubuntu, not
    generated programs. Ordinary requests retain the advisory draft behavior.
    """
    if type(goal) is not str or not goal.strip() or len(goal) > 24000:
        raise KioskError("Goal must be nonblank text of at most 24000 characters")
    try:
        goal.encode("utf-8")
    except UnicodeError as exc:
        raise KioskError("Goal must be valid UTF-8 text") from exc
    if type(source) is not str or SOURCE_ID.fullmatch(source) is None:
        raise KioskError("Use a registered source ID; paths and model URLs are not accepted")
    if type(offset) is not int or not 0 <= offset <= MAX_OFFSET:
        raise KioskError("Source offset must be an integer from 0 to 9007199254740991")
    if type(limit) is not int or not 1 <= limit <= 4000:
        raise KioskError("Source limit must be between 1 and 4000 characters")
    if type(web_mode) is not str or web_mode not in WEB_MODES:
        raise KioskError("Use web_mode off, auto, search or fetch")
    if type(calculation_mode) is not str or calculation_mode not in CALCULATION_MODES:
        raise KioskError("Use calculation_mode off or auto")
    if web_goal is not None:
        if type(web_goal) is not str or not web_goal.strip() or len(web_goal)>24000:
            raise KioskError("Web intent must be the bounded original owner prompt")
        try:web_goal.encode("utf8")
        except UnicodeError as exc:raise KioskError("Web intent must be valid UTF-8 text") from exc
        if not goal.startswith(web_goal):
            raise KioskError("Web intent must match the complete owner prefix of the local goal")
    calculation = calculation_mode == "auto" and calculation_intent(goal)
    if calculation and len(goal) > 2000:
        raise KioskError('A typed calculation keeps its 2000-character planner limit; use complete separate finite steps')
    request = {"operation": "start", "mode": "calculation" if calculation else "draft", "goal": goal,
               "source": source, "offset": offset, "limit": limit, "trials": 1}
    if not calculation:
        request["web_mode"] = web_mode
        if web_goal is not None:request["web_goal"] = web_goal
    answer = generation(request)
    if type(answer) is not dict or type(answer.get("id")) is not str or JOB_ID.fullmatch(answer["id"]) is None:
        raise KioskError("No valid job receipt was returned. Do not repeat the action automatically")
    return answer


def control(operation, ident=None):
    """Read/control an owned job; ownership is checked by the existing engine."""
    if type(operation) is not str:
        raise KioskError("Use status, pause, resume, cancel or list")
    if operation == "list":
        if ident is not None:
            raise KioskError("list does not accept a job ID")
        return generation({"operation": "list"})
    if operation not in CONTROLS:
        raise KioskError("Use status, pause, resume, cancel or list")
    return generation({"operation": operation, "id": _job_id(ident)})


def _bounded_status(ident, remaining):
    """One read-only status call with a deadline shorter than the SDK timeout.

    A final read may finish in a daemon thread after the waiter's deadline. It
    cannot submit, resume or execute work. No replacement query is sent then.
    """
    responses = queue.Queue(maxsize=1)

    def read():
        try:
            responses.put((True, control("status", ident)))
        except Exception as exc:
            responses.put((False, exc))

    threading.Thread(target=read, daemon=True, name="OmegaReadOnlyStatus").start()
    try:
        success, value = responses.get(timeout=remaining)
    except queue.Empty as exc:
        raise KioskError("Wait deadline reached; the read-only status query may finish later") from exc
    if not success:
        raise value
    return value


def wait_for_job(ident, *, timeout=90, clock=None, sleeper=None, reader=None):
    """Observe an existing owned job for at most 90 seconds; never submit one."""
    ident = _job_id(ident)
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 90:
        raise KioskError("Wait timeout must be greater than zero and at most 90 seconds")
    clock = clock or time.monotonic
    sleeper = sleeper or time.sleep
    reader = reader or _bounded_status
    deadline = clock() + timeout
    try:
        while True:
            remaining = deadline - clock()
            if remaining <= 0:
                raise KioskError("Waiting timed out; inspect this saved job later instead of submitting it again")
            answer = reader(ident, remaining)
            if type(answer) is not dict or answer.get("id") != ident or type(answer.get("status")) is not str:
                raise KioskError("Status returned invalid job metadata; keep the accepted job ID")
            if clock() > deadline:
                raise KioskError("Waiting timed out; inspect this saved job later instead of submitting it again")
            if answer["status"] in WAIT_STOP:
                return answer
            remaining = deadline - clock()
            if remaining <= 0:
                raise KioskError("Waiting timed out; inspect this saved job later instead of submitting it again")
            sleeper(min(1, remaining))
    except KioskError as exc:
        exc.job_id = ident
        raise
    except Exception as exc:
        error = KioskError("Could not read the saved job status; keep its ID and do not repeat start automatically")
        error.job_id = ident
        raise error from exc


def _show_advisory(answer):
    draft = answer.get("draft") if type(answer) is dict else None
    if type(draft) is not dict or draft.get("available") is not True:
        return
    content = draft.get("content")
    if (type(content) is not str or draft.get("trust") != "unverified_generated_text"
            or len(content.encode("utf-8")) > 32000):
        raise KioskError("Returned advisory draft has invalid text or exceeds its display limit")
    # Render terminal controls as visible escapes; generated text remains data.
    displayed = "".join(char if char in "\n\t" or (ord(char) >= 32 and not 127 <= ord(char) < 160)
                        else f"\\u{ord(char):04x}" for char in content)
    sys.stdout.write("\nADVISORY DRAFT - UNVERIFIED AND NOT EXECUTED\n\n" + displayed + "\n\n")


def _show_calculation(answer):
    if type(answer) is not dict or answer.get("status") not in CALCULATION_STATES:
        return
    artifact = answer.get("calculation", {})
    content = artifact.get("content") if type(artifact) is dict else None
    if type(content) is not str:
        return
    import hashlib
    if (artifact.get("available") is not True or artifact.get("trust") != "checked_calculation"
            or artifact.get("truncated") is not False or len(content.encode("utf8")) > 24000
            or hashlib.sha256(content.encode("utf8")).hexdigest() != artifact.get("sha256")):
        raise KioskError("Saved calculation evidence integrity could not be confirmed")
    displayed = "".join(char if char in "\n\t" or (ord(char) >= 32 and not 127 <= ord(char) < 160)
                        else f"\\u{ord(char):04x}" for char in content)
    sys.stdout.write("\nRECORDED CALCULATION - CHECKS APPLY TO SUPPLIED INPUTS ONLY\n\n" + displayed + "\n\n")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise KioskError(message)


def _parser():
    parser = _Parser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True,
                                    parser_class=_Parser)
    draft = commands.add_parser("start", help="Request one local AI draft with optional public-web context")
    draft.add_argument("--goal", required=True, help="Explicit draft goal, at most 2000 characters")
    draft.add_argument("--source", default=DEFAULT_SOURCE,
                       help="Owner-registered reference ID, not a path or URL")
    draft.add_argument("--offset", type=int, default=0)
    draft.add_argument("--limit", type=int, default=4000)
    draft.add_argument("--web-mode", default="auto", choices=sorted(WEB_MODES),
                       help="auto: current-goal public URL/fact lookup; off: local draft only")
    draft.add_argument("--calculation-mode", default="auto", choices=sorted(CALCULATION_MODES),
                       help="auto: explicit mathematical request uses one closed proposal; off: advisory draft only")
    for operation in sorted(CONTROLS):
        command = commands.add_parser(operation, help=operation + " one owned job")
        command.add_argument("id", help="Actual job ID returned by start")
    waiter = commands.add_parser("wait", help="Read an existing job until finished, paused or 90 seconds")
    waiter.add_argument("id", help="Actual job ID returned by start; no new job is submitted")
    commands.add_parser("list", help="List generation jobs belonging to omega")
    return parser


def main(argv=None, *, input_fn=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    accepted_id = None
    try:
        if not arguments:
            reader = input_fn or input
            goal = reader("Describe one assistant draft to request (maximum 2000 characters): ")
            receipt = start(goal)
            accepted_id = receipt["id"]
            sys.stdout.write(json.dumps({"ok": True, "event": "submitted", "result": receipt},
                                        ensure_ascii=True, allow_nan=False) + "\n")
            sys.stdout.flush()
            sys.stdout.write("Waiting up to 90 seconds for this saved job; no new draft is submitted.\n")
            sys.stdout.flush()
            answer = wait_for_job(accepted_id)
            _show_advisory(answer)
            _show_calculation(answer)
        else:
            parsed = _parser().parse_args(arguments)
            if parsed.operation == "start":
                answer = start(parsed.goal, source=parsed.source,
                               offset=parsed.offset, limit=parsed.limit, web_mode=parsed.web_mode,
                               calculation_mode=parsed.calculation_mode)
            elif parsed.operation == "wait":
                accepted_id = _job_id(parsed.id)
                answer = wait_for_job(accepted_id)
            else:
                answer = control(parsed.operation, getattr(parsed, "id", None))
        result = {"ok": True, "result": answer}
        code = 0
    except EOFError:
        result = {"ok": False, "error": "No goal was supplied; use start --goal or the interactive launcher",
                  "integration_receipt": None, "request_id": None}
        code = 1
    except KioskError as exc:
        result = {"ok": False, "error": str(exc),
                  "integration_receipt": exc.integration_receipt,
                  "request_id": exc.request_id}
        if accepted_id or getattr(exc, "job_id", None):
            result["job_id"] = accepted_id or exc.job_id
        code = 1
    except KeyboardInterrupt:
        result = {"ok": False, "error": "Interrupted. Inspect the saved job if submitted; do not repeat automatically",
                  "job_id": accepted_id, "integration_receipt": None, "request_id": None}
        code = 130
    sys.stdout.write(json.dumps(result, ensure_ascii=True, allow_nan=False) + "\n")
    return code



def coordinate(command):
    """Normal Omega companion entry to bounded reciprocal local tasks."""
    from omega_execution_kiosk import coordinate as delegate
    return delegate(command)

if __name__ == "__main__":
    raise SystemExit(main())
