---
description: Resume work from docs/PLAN.md (cold-start protocol)
---

# /resume

Resume the project from the state recorded in git. Do not rely on any earlier conversation.
`CLAUDE.md` is already in context, since Claude Code loads it at session start: do not read it
again.

1. Sync, then read only what the work needs from `docs/PLAN.md`: `Current state` (the source of
   truth, which the maintainer reads directly), the active milestone's work queue, and the requests
   for the maintainer. The finished milestones and the pointers are history; open them only when a
   task needs them.

   ```bash
   git fetch --prune -q && git status -sb
   m=$(sed -n 's/^- Active milestone: \(M[0-9]*\).*/\1/p' docs/PLAN.md)
   awk -v m="$m" '/^## /{show = /^## Current state/ || index($0, "## " m " ") == 1 || /^## Requests/} show' docs/PLAN.md
   ```

2. Orient on GitHub, asking only for the fields the next steps use:

   ```bash
   gh pr list --state open --json number,title,headRefName,autoMergeRequest \
     -q '.[] | "#\(.number) \(.headRefName) auto=\(.autoMergeRequest != null): \(.title)"'
   for n in $(gh pr list --state open --json number -q '.[].number'); do
     echo "#$n: $(gh pr checks "$n" --json name,bucket -q '[.[] | select(.bucket != "pass" and .bucket != "skipping") | "\(.name) \(.bucket)"] | if length == 0 then "every check passes" else join("; ") end')"
   done
   gh pr list --state merged --base main --limit 3 --json number,title -q '.[] | "#\(.number) \(.title)"'
   git show origin/main:docs/PLAN.md | python3 scripts/check_plan_sync.py --plan -
   gh issue list --state open --milestone "$(sed -n 's/^- Active milestone: //p' docs/PLAN.md)" \
     --json number,title -q '.[] | "#\(.number) \(.title)"'
   ```

3. Reconcile. Any mismatch (a merged PR not recorded, a closed issue still bare, a missing branch)
   means the protocol slipped: trust GitHub and fix `Current state` before anything else, on the
   active branch or in a `docs(plan)` PR merged straight away.
4. If `Blocked on` is not "nothing", report the blocker in one line and continue with the next
   unblocked item of the work queue instead of waiting.
5. Execute `Next action`, following the working protocol in `CLAUDE.md`: update `Current state`
   after every discrete unit of work, and write the post-merge state as the last commit of a PR.
6. Before every PR you open, check `docs/DISSERTATION_CONTEXT.md`: if the change extends, refines,
   contradicts or concretizes the qualification, append an entry to `docs/DIVERGENCE_LOG.md`.
