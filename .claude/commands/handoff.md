---
description: Record the session state in docs/PLAN.md, commit it, print a 3-line summary
---

# /handoff

End the session so that a cold session can continue with `/resume`.

1. Update the `Current state` block at the top of `docs/PLAN.md`. Fill in all six fields:
   - `Active milestone`, `Active issue` (number + title), `Active branch` (or "none").
   - `Last merged PR`: the number and title, from `gh pr list --state merged --limit 1`.
   - `Next action`: one concrete, executable sentence (branch, files, command, issue). A reader who
     has never seen this conversation must be able to do it without asking anything.
   - `Blocked on`: the blocker and who can lift it, or "nothing".
   Also tick finished items in the milestone checklist and the work queue.
2. Commit only `docs/PLAN.md` with `docs(plan): handoff - <short reason>`:
   - on the active branch if there is one, then push it;
   - otherwise on a new branch `docs/m<N>-plan-handoff`, push, open a PR with `gh pr create`, and
     squash-merge it once CI is green. Never commit to `main` directly.
3. Print exactly three lines:
   - `Done: <what this session finished>`
   - `State: <milestone, branch, open PRs>`
   - `Next: <the Next action sentence>`
