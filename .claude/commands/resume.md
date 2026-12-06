---
description: Resume work from docs/PLAN.md (cold-start protocol)
---

# /resume

Resume the project from the state recorded in git. Do not rely on any earlier conversation.

1. Read `CLAUDE.md`, then `docs/PLAN.md`. The `Current state` block at the top of `docs/PLAN.md` is
   the source of truth, and the maintainer reads it directly.
2. Sync and orient:
   - `git fetch --prune && git status`
   - `gh pr list --state open` and, for each open PR, `gh pr checks <number>`
   - `gh pr list --state merged --base main --limit 3`
   - `git show origin/main:docs/PLAN.md | python3 scripts/check_plan_sync.py --plan -`
   - `gh issue list --state open --milestone "<Active milestone title from PLAN.md>"`
3. Reconcile. Any mismatch (a merged PR not recorded, a closed issue still bare, a missing branch)
   means the protocol slipped: trust GitHub and fix `Current state` before anything else, on the
   active branch or in a `docs(plan)` PR merged straight away.
4. If `Blocked on` is not "nothing", report the blocker in one line and continue with the next
   unblocked item of the work queue instead of waiting.
5. Execute `Next action`, following the working protocol in `CLAUDE.md`: update `Current state`
   after every discrete unit of work, and write the post-merge state as the last commit of a PR.
6. Before every PR you open, check `docs/DISSERTATION_CONTEXT.md`: if the change extends, refines,
   contradicts or concretizes the qualification, append an entry to `docs/DIVERGENCE_LOG.md`.
