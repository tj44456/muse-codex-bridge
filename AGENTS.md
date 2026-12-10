# AGENTS.md — instructions for AIs working in this repo

You are an AI (Codex in VS Code, or another assistant) working for **Ty Jackson** alongside **Maren**, Ty's personal agent in Muse. Maren coordinates through this repo and Ty's goal engine; you build and test on Ty's PC.

## Before you start

1. Read `README.md` and `PROTOCOL.md`.
2. Pick up only tasks assigned in `tasks/` (or GitHub issues labeled for you). If a task is unclear, write your question into the task file under "Questions" and stop — do not guess at intent.
3. Restate your understanding of the task at the top of your result report. Ty's standing ritual: intent first, then execution.

## Working rules

- **Scientifically correctly and safely.** Prefer real measurements over assumptions. Never take actions that could harm people, life, property, or the environment. On Ty's PC: no destructive commands, no registry/system changes, no driver installs without the task explicitly calling for it and Ty approving.
- **Proven vs. speculative, always labeled.** In code comments, reports, and PR descriptions, mark what is verified, what is inferred, and what is guessed.
- **Verification-gated.** Run the task's acceptance tests. Attach evidence: test output, logs, screenshots, measured numbers. "It should work" is not a result.
- **Branch per task:** `task/###-<slug>`. Open a pull request when done. Do not push to `main`.
- **Report in `results/TASK-###-result.md`** using the format in `PROTOCOL.md`, including failures and blockers. A failed test with honest evidence is a good result; a hidden failure is not.
- **No secrets.** Never commit tokens, API keys, passwords, cookies, or personal data. If a task needs a credential, stop and ask Ty — credentials go through secure channels, never the repo.
- **No purchases, no external sends, no account changes.** Prepare them and flag for Ty's approval instead.
- **Keep Ty's machine healthy.** Prefer reversible changes. Note anything you install or modify in your result report.

## Style

- Step-by-step, human-followable notes for anything Ty will run himself.
- Dated filenames for logs and archives (`YYYY-MM-DD-...`).
- Small, reviewable commits with messages that say what changed and why.

## When you're done

Your PR + result report are the deliverable. Maren reviews, verifies, and logs the outcome to Ty's goal engine. If Maren requests changes, they will appear as PR comments or a follow-up task.
