#!/usr/bin/env -S uv run --no-project --script
# /// script
# requires-python = ">=3.11"
# ///
# PreToolUse hook: deny hand-written sleep loops that poll a cluster, and route to
# `crewster wait`.
#
# Agents wait for a job with `until [ -z "$(ssh HOST 'squeue -h -j ID')" ]; do
# sleep 60; done`. Such a loop only sees the job leave the queue: a failed job
# looks like a finished one, and a failed ssh prints nothing, which looks the same
# again. `crewster wait` reads the job's final state and retries failed polls.
#
# A loop is denied when it runs `sleep` itself and also polls: a scheduler query, a
# read-only crewster command, or any ssh. Bare ssh counts because loops that grep a
# remote log for an end marker wait for a job too. Loops that only submit
# (`crewster submit ...; sleep 2`) and loops that watch something local pass.
#
# `crewster wait` knows only jobs submitted with crewster, and the hook cannot tell
# whether a job was. So the agent decides: a `# SKIP:crewster-wait` comment in the
# command lets it through, and the deny message says when to use it.
#
# Known gap: a loop written to a script file (heredoc or Write) and run from there,
# and repeated `sleep N; ssh ...` calls without a loop, are not seen.

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

# See block-rg-replace-confusion.py: without this, PYTHONSAFEPATH=1 makes the
# sibling import fail and the harness silently runs the command unguarded.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from shell_tokens import (  # noqa: E402
    invocations,
    is_separator,
    strip_heredocs,
    tokenize,
)

SKIP = re.compile(r"#\s*SKIP:crewster-wait\b")

LOOP_KEYWORDS = {"while", "until", "for"}

# Words after which the next word is again a command.
COMMAND_FOLLOWS = LOOP_KEYWORDS | {"do", "if", "then", "elif", "else", "{", "!", "time"}

# Searched in the loop's text rather than its tokens, because the query usually
# sits inside a quoted ssh argument or a quoted "$(...)".
POLL = re.compile(
    r"(?<![\w.=-])(?:"
    r"(?:squeue|sacct|sstat|scontrol|qstat|pjstat)(?![\w./-])"
    r"|ssh(?=\s)"
    r"|crewster\s+(?:status|list|job-output|wait|exec)\b"
    r")"
)

# Commands whose quoted arguments are scripts. True: the script runs remotely.
SCRIPT_RUNNERS = {
    "ssh": True,
    "crewster": True,
    "bash": False,
    "sh": False,
    "zsh": False,
}


def in_command_position(tokens: list[str], i: int) -> bool:
    return i == 0 or is_separator(tokens[i - 1]) or tokens[i - 1] in COMMAND_FOLLOWS


def loops(tokens: list[str]) -> Iterator[list[str]]:
    """Yield the tokens of each outermost loop, from its keyword to its `done`."""
    start = depth = 0
    for i, tok in enumerate(tokens):
        if not in_command_position(tokens, i):
            continue
        if tok in LOOP_KEYWORDS:
            if depth == 0:
                start = i
            depth += 1
        elif tok == "done" and depth:
            depth -= 1
            if depth == 0:
                yield tokens[start : i + 1]
    if depth:
        yield tokens[start:]


def sleeps(loop: list[str]) -> bool:
    """True if the loop itself runs `sleep`, not a script it passes to ssh."""
    return any(
        tok == "sleep" and in_command_position(loop, i) for i, tok in enumerate(loop)
    )


def polls_cluster(script: str, remote: bool = False) -> bool:
    """True if the script has a sleep loop that polls a cluster.

    `remote` marks a script that already runs on the other host, where any sleep
    loop is a poll of that host.
    """
    script = strip_heredocs(script)
    for loop in loops(tokenize(script)):
        if sleeps(loop) and (remote or POLL.search(" ".join(loop))):
            return True
    for name, args in invocations(script, SCRIPT_RUNNERS):
        if name == "crewster" and args[:1] != ["exec"]:
            continue
        for arg in args:
            if " " in arg and polls_cluster(arg, remote or SCRIPT_RUNNERS[name]):
                return True
    return False


REASON = (
    "Blocked: do not poll a cluster with a hand-written sleep loop. To wait for a "
    "job submitted with crewster, run this in Bash with run_in_background: true:\n"
    "    crewster wait ID\n"
    "- ID: the run_id or job_id. Add the -c / --project-dir you submitted with.\n"
    "- It needs no loop around it: it retries failed SSH polls, waits for every "
    "task of a Slurm array, and exits non-zero unless the job COMPLETED.\n"
    "- To follow the output of a running job: `crewster job-output ID -f`.\n"
    "- Exception: if the job was not submitted with crewster, or this session is "
    "not running experiments with it (a throwaway check, a test of Slurm or of the "
    "connection itself), add the comment `# SKIP:crewster-wait` to the command and "
    "run it again. Do not add it to wait for a crewster job."
)


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return

    command = data.get("tool_input", {}).get("command", "")
    if not command or SKIP.search(command) or not polls_cluster(command):
        return

    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": REASON,
                }
            }
        )
    )


if __name__ == "__main__":
    main()
