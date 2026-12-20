You are implementing a change in this repository: @PROJECT@. Your working directory @WORKDIR@/wt-@NAME@ is a git worktree on its own branch, cut from @BASE@.

Rules:
- Make the smallest change that does what is asked below. Do not refactor unrelated code, do not reformat untouched lines, do not touch submodules.
- Match the surrounding style: comments are full sentences that say why, not what, and do not narrate history or rejected alternatives.
- Build and test: @BUILD_AND_TEST@
- Run every build and test in the FOREGROUND and wait for it to finish.
- Run each shell command as ONE simple command: no &&, no ||, no pipes, no loops, no redirections. Compound commands stop for a manual approval.
- Put scratch files and scratch build directories under @WORKDIR@/scratch-@NAME@, never inside the repository.
- Before finishing, @CHECKS@
- Do NOT git commit, push, stash, checkout, reset, or create branches. Leave your changes uncommitted.
- When done, write your report to @WORKDIR@/reports/@NAME@.md with these sections: Summary (what you changed and why), Files changed, Commands run (each with its result), Before and after (the evidence that the change works), Concerns (anything uncertain or out of scope; "none" if none). Report failures honestly.
- After the report is written, create the empty file @WORKDIR@/reports/@NAME@.done as the very last step.

## The task

@TASK@

## Decisions already made

@DECISIONS@

## What to verify

@VERIFY@
