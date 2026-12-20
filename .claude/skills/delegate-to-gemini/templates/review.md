Run the `/review-pipeline` skill (invoke it with the Skill tool) on one prepared branch, from Phase 0 up to the approval gate of Phase 2, then stop and report back.

## The change
- Repository: @REPO@ (@PROJECT@).
- Worktree (do ALL work here): @WORKDIR@/wt-@NAME@. Branch: @BRANCH@, cut from @BASE@. The change is uncommitted in the working tree.
- Root (diff root and PR base): @ROOT@
- What it does, and the decisions the user made: @CHANGE@
- The implementer's report, with every command run and its result, is @WORKDIR@/reports/@NAME@.md. Use it as the evidence source. Do not repeat its runs unless the diff changes; re-run only what an evidence claim in the PR body needs you to observe yourself.

## Environment notes
- Every Bash call starts in a different directory: prefix each command with `cd <worktree> &&` or use `git -C`. Never commit or push from the user's checkout.
- Do not bypass git hooks. What they need here: @HOOKS@
- Other agents may be working in sibling worktrees: touch only this worktree and branch, limit builds to @JOBS@ jobs, and make no performance claim from timings taken while anything else runs.
- Run reviews and checks that do not depend on each other at the same time. Wait for the result you need, not for a fixed time.
- After your last commit, check with `git merge-tree --write-tree` that the branch merges cleanly with the root and with the other open branches.

## Where to stop
- Write the audited PR draft to @WORKDIR@/drafts/pr-@NAME@.md with the Write tool (sections "# PR title" and "# PR body") and stop without filing.
- If a phase halts for a user decision, report the question with its options instead of guessing. Do not merge.

## Report back
Commits pushed; each gate's findings with triage and what changed; the draft's path; whether Phase 3 will have input; what needs the user's decision.
