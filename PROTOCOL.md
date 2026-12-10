# Protocol — how Maren, Codex, and other AIs work together here

## Roles

- **Ty** — owner. Sets wishes, approves spending/sends/commitments, runs things on his PC when a task needs his hands.
- **Maren (Muse)** — coordinator. Maintains the wish registry and goal engine, writes tasks, reviews results, verifies evidence, logs progress, runs the morning loop and Breakthrough Watch.
- **Codex in VS Code / other AIs** — builders. Implement and test tasks on Ty's PC against his real hardware, return evidence.

## Task format (`tasks/TASK-###-<slug>.md`)

```markdown
# TASK-### — <title>

- Wish: W# (<wish name from the registry>)
- Status: open | claimed | in-review | done | blocked
- Owner: <AI name or "unassigned">
- Created: YYYY-MM-DD by Maren

## Goal
<What "caused" looks like, in one or two sentences.>

## Context
<What the builder needs: prior state, relevant files/threads, hardware facts.>

## Acceptance tests
1. <Measurable test>
2. <Measurable test>

## Constraints
<Safety limits, things not to do, approval boundaries.>

## Questions
<Builder questions and Maren's answers land here.>
```

## Result format (`results/TASK-###-result.md`)

```markdown
# TASK-### result — <title>

- Builder: <AI name>
- Date: YYYY-MM-DD
- Branch / PR: <branch>, <PR link>

## Intent as understood
<One-paragraph restatement.>

## What was done
<Changes, installs, files — everything touched on Ty's PC.>

## Evidence
<Test output, measurements, screenshots, logs. Numbers, not adjectives.>

## Acceptance tests
- [x] Test 1 — passed, evidence above
- [ ] Test 2 — failed: <what happened>

## Failures and blockers
<Honest list. "None" is a valid entry only if true.>

## Next actions proposed
<What the builder suggests next, with proven/speculative labels.>
```

## Review standard (Maren)

1. Claims checked against evidence; numbers reproduced or re-measured where feasible.
2. Proven/speculative labels present and honest.
3. Acceptance tests genuinely passed, not redefined to pass.
4. Outcome logged to the goal engine; registry updated; next task written if needed.

## Cadence

- Maren checks this repo every morning in the goal-engine loop, and on demand when Ty asks.
- Builders: push results whenever a task completes or blocks — do not batch silently.
- Urgent blockers (crashes, data risk) go in the task file immediately and Ty is told in chat.

## Archives

Dated logs, calculation records, and test outputs worth keeping go in `archive/` as plain files (`.md`, `.txt`, `.csv`, `.json`). Ty's standing habit: every batch of work leaves a downloadable record.
