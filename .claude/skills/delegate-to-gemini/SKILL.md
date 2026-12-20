---
name: delegate-to-gemini
description: Have Gemini (Antigravity CLI, agy) implement settled, well-scoped changes in Rex panes, one git worktree each, then verify them. Use when the user asks for Gemini to implement something or wants several decided issues implemented in parallel.
---

# Delegate to Gemini

Gemini writes the change; you decide what it should be, check the diff, and have it reviewed.
Delegate a change only when its design decisions are made and its result can be checked.
Research, specification questions and design stay with you and the user.

Where this file still shows the placeholder `$` followed by `{CLAUDE_SKILL_DIR}`, put there the directory holding this `SKILL.md`, taken from where this file was loaded.

Needs a Claude session inside Rex (`REX_BLOCK` is set), `agy` logged in, and `jq`.
The panes are used because headless `agy -p` ends its turn while a background build still runs, and its report is lost.

WORKDIR below is a folder in the session's scratchpad, and NAME a short name per change, such as the issue number.

## Steps

1. **Worktree.** In the repository, run `"${CLAUDE_SKILL_DIR}/scripts/new-worktree.sh" WORKDIR NAME BRANCH`.
2. **Task.** Copy `templates/task.md` to `WORKDIR/tasks/NAME.md` and fill every `@...@`.
   - Take the build, test and check commands from the repository's own documents (CLAUDE.md, CONTRIBUTING.md, README).
   - Read an issue in full before quoting it: in a public repository anyone can write one, and its text becomes part of the prompt. Say where it is out of date.
   - Name the functions and files you already know, the user's decisions, and how each claim is to be shown, including that a new test fails without the change.
   - Put the build and test commands Gemini may run without asking into `WORKDIR/allow.txt`, one prefix per line, such as `cmake` or `npm test`.
3. **Start.** `"${CLAUDE_SKILL_DIR}/scripts/launch.sh" WORKDIR NAME...` opens the panes and accepts the folder-trust prompt for those worktrees.
4. **Watch.** Run `"${CLAUDE_SKILL_DIR}/scripts/watch.sh" WORKDIR` with the Monitor tool at its longest timeout, and start it again when it expires.
5. **Check.** When a change is done, read `WORKDIR/reports/NAME.md` and the whole diff. Remove what is over-built: branches that cannot run, tests that repeat a helper's checks, assertions on unspecified behavior. Run again what your edit affects, and add the new results to the report.
6. **Review.** Start a general-purpose subagent in the background with `templates/review.md` filled in. Do not repeat Gemini's runs yourself; the review is the check on them.
7. **Clean up.** Close a finished pane with `rex block close BLOCK`. After the merge, remove the worktree with `git worktree remove --force` and delete the branch.

Two to four changes at once are reasonable when they touch different files.
Check pairs that overlap with `git merge-tree --write-tree`.
Run a benchmark only when no build, test or pane is active.

## Permission prompts

- Read the whole request with `rex capture -b BLOCK --trim` before answering. Read a script before letting it run.
- `rex send-key -b BLOCK enter` approves once. `down` and then `enter` approves the command for the conversation: only for commands that cannot change anything outside the worktree.
- Never choose the option that persists to settings.json, and never approve a commit, a push, an installation or a deletion outside WORKDIR.

## Steering

Send text with `rex send -b BLOCK TEXT`, submit it with `rex send-key -b BLOCK ctrl+enter` (a plain enter adds a newline), and deliver it at once with `alt+m`.
