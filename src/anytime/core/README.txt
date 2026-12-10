EXACT ANYTIME BRIGHTNESS DEMONSTRATION
Local CPU implementation, 2026-12-10

This is a bounded synthetic calculator, not a display calibration or a general
method that guarantees arbitrary wishes. It evaluates the exact fixed model:
  E(g) = max(abs(g/2 - 2/5), abs(g - 1/2)), 0 <= g <= 1.

The Piyavskii-Shubert method chooses the smallest interval lower bound, breaking
ties by the smaller next gain. Fraction arithmetic preserves every exact gain
and error. The valid Lipschitz constant for this model is 1. The implementation
also independently minimizes the envelope of the four affine errors by checking
their intersections and the endpoints. Its optimum is g=3/5, E=1/10.

Observed known answers:
  evaluations   gain         U             B             U-B
  3             1/2          3/20          3/40          3/40
  9             383/640      129/1280      51/512        3/2560

The certified gap is 64 times smaller after the six additional evaluations.
The fourth evaluation improves neither the best error nor the certified gap;
the result reports that explicitly. More processing is not labeled as a new
physical observation, nor is every step claimed to produce an improvement.

PURE API FOR AN EXISTING ASSISTANT/CALCULATOR ADAPTER
  import anytime_core
  first = anytime_core.evaluate_brightness(3)
  resumed = anytime_core.evaluate_brightness(
      9, input_state=first['checkpoint_state'])
  repeated = anytime_core.evaluate_brightness(
      9, input_state=resumed['checkpoint_state'])

evaluate_brightness(max_evaluations, tolerance='0', input_state=None,
                    job_key='brightness-demo', max_new_evaluations=32)
All arguments after max_evaluations are keyword-only. max_evaluations is the
TOTAL target, not an increment. The pure API does not read files, use a clock,
send requests or control devices. Repeating the target budget adds zero work.
The returned state is JSON data, with a checksum and a strict fixed schema.
validate_state(state, job_key=...) validates and returns a clean copy.

The state is checked by replaying every deterministic sample and recalculating
its exact score. Recomputing a checksum after changing the objective, gain,
score, ordering or evaluation count does not bypass this validation. The hash
is an integrity check, not an authorization signature.

FINITE LIMITS
Total evaluations: 2..128. Newly computed evaluations per call: 2..32 maximum
(resuming may need only one or zero). File checkpoint: at most 1 MiB. Tolerance
is an exact decimal/fraction string from 0 to 1. A larger job must deliberately
be split into validated slices; this does not make memory/time unlimited.

DISK CHECKPOINT CLI
Run these in a PowerShell terminal. This creates only the named local file and
its reusable OS lock file in the current folder; choose a writable project
folder. Keeping the same filename and job key is how a later process resumes.

  & 'F:\logic-theorist\.venv\Scripts\python.exe' 'F:\logic-theorist\execution-kiosk-agents\anytime-computations-20261210\core\anytime_core.py' run --evaluations 3 --checkpoint .\brightness-checkpoint.json
  & 'F:\logic-theorist\.venv\Scripts\python.exe' 'F:\logic-theorist\execution-kiosk-agents\anytime-computations-20261210\core\anytime_core.py' run --evaluations 9 --checkpoint .\brightness-checkpoint.json
  & 'F:\logic-theorist\.venv\Scripts\python.exe' 'F:\logic-theorist\execution-kiosk-agents\anytime-computations-20261210\core\anytime_core.py' inspect .\brightness-checkpoint.json

Each newly evaluated point is saved using write/flush/fsync followed by atomic
replacement. Checkpoint data is never partially written over its prior file.
The CLI yields between evaluations after its default two-second soft time
budget; --time-budget-seconds accepts 0.01..5. Filesystem scheduling can exceed
that elapsed time, so it is not a hard real-time guarantee. --max-new-evaluations
provides the additional deterministic work cap. --expected-revision supports a
compare-and-swap check; 0 requires no prior checkpoint.

Existing checkpoints with another job/input, damaged data or stale expected
revisions are rejected without modification. Busy processes are not interrupted.
The OS releases its byte lock if the owning process crashes; the lock file can
remain and does not need deleting. Sudden power loss/hardware corruption is not
proved harmless: unreadable or invalid persisted state is rejected. This tool
does not erase unknown work to continue. Replaying an old smaller total target
does not rewind a newer valid state.

VERIFICATION
Run from this core directory:
  & 'F:\logic-theorist\.venv\Scripts\python.exe' -m unittest -v test_anytime_core.py
29 tests passed on this Windows machine. They include exact fixture rows,
independent optimum checks, deterministic pure resume, actual separate-process
save/restart, duplicate work, no-gain evaluation, input/score tampering, damaged
files, forced commit failure, checkpoint-each-step recovery, process-death lock
release, busy-lock rejection, resource limits, no file access in the pure API,
and no wall-clock dependence in the pure API.

This code is provided for the existing closed integration layer. It does not
install or modify assistant services, take over a device, change model weights,
or claim that a solution was applied to an actual display. Source handoff is
reference data: Codex_VSCode_Handoff_Anytime_Computations (1).txt. The parent
integration records its original source hash and relevant source references.
