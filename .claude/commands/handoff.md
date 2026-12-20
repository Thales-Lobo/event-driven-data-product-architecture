---
description: Record the session state in docs/PLAN.md, commit it, print a 3-line summary
---

# /handoff

Make `docs/PLAN.md` true right now, so that the maintainer, or a session after a compaction, can
continue from it. Run it after every discrete unit of work, not only at the end of a session.

1. Update the `Current state` block at the top of `docs/PLAN.md`. Fill in all six fields:
   - `Active milestone`, `Active issue` (number + title), `Active branch` (or "none").
   - `Last merged PR`: number and title of the most recent PR merged into `main`
     (`gh pr list --state merged --base main --limit 1`). In a PR's last commit before merging,
     this PR itself.
   - `Next action`: one concrete, executable sentence (branch, files, command, issue). A reader who
     has never seen this conversation must be able to do it without asking anything.
   - `Blocked on`: the blocker and who can lift it, or "nothing".
   Also tick (`✓`) finished items in the milestone table and the work queue. In a PR's last
   commit, run `uv run python scripts/progress.py --write --pr <N>` too: from GitHub's milestones,
   it rewrites the milestones completed in `README.md`, the table per milestone in `docs/PLAN.md`,
   and their bars in `docs/progress/`.
2. Commit only `docs/PLAN.md`, and `README.md` and `docs/progress/` when the progress changed, with
   `docs(plan): <short reason>`:
   - on the active branch if there is one, then push it, unless a `wip:` commit is below it: the
     pre-push hook refuses that, and the PLAN.md commit goes up with the finished unit;
   - otherwise on a new branch `docs/m<N>-plan-handoff`, push, open a PR with `gh pr create`, and
     enable auto-merge (`gh pr merge --auto --squash`); GitHub merges it once `ok` is green. Never
     commit to `main` directly, and never wait in a sleep loop (`CONTRIBUTING.md`, Waiting).
3. Print exactly three lines:
   - `Done: <what was finished>`
   - `State: <milestone, branch, open PRs>`
   - `Next: <the Next action sentence>`
