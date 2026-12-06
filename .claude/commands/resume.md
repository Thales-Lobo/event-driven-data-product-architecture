---
description: Resume work from docs/PLAN.md (cold-start protocol)
---

# /resume

Resume the project from the state recorded in git. Do not rely on any earlier conversation.

1. Read `CLAUDE.md`, then `docs/PLAN.md`. The `Current state` block at the top of `docs/PLAN.md` is
   the source of truth.
2. Sync and orient:
   - `git fetch --prune && git status`
   - `gh pr list --state open` and, for each open PR, `gh pr checks <number>`
   - `gh issue list --state open --milestone "<Active milestone title from PLAN.md>"`
3. Reconcile: if a PR named in `Current state` was merged since, or the active branch no longer
   exists, trust GitHub, then fix `Current state` as the first commit of your next PR.
4. If `Blocked on` is not "nothing", report the blocker in one line and continue with the next
   unblocked item of the work queue instead of waiting.
5. Execute `Next action`, following the working protocol in `CLAUDE.md` (branch naming, Conventional
   Commits, PR body, divergence log, `docs/PLAN.md` updated as the last commit of every PR).
6. Before every PR you open, check `docs/DISSERTATION_CONTEXT.md`: if the change extends, refines,
   contradicts or concretizes the qualification, append an entry to `docs/DIVERGENCE_LOG.md`.
