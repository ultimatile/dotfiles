#!/usr/bin/env -S uv run --no-project --script
# /// script
# requires-python = ">=3.11"
# ///
# PreToolUse hook: block a `cd` back to OLDPWD when nothing in the same command
# has set OLDPWD.
#
# Every Bash tool call starts a new shell, in which OLDPWD is unset. Unquoted
# `cd $OLDPWD` then expands to a bare `cd`, which goes to the home directory and
# exits 0, so the rest of the command runs there: `cd $OLDPWD; crewster sync
# --push --project-dir .` uploaded the whole home directory to a cluster.
# `cd "$OLDPWD"` and `cd -` fail instead of moving, but after a `;` the rest
# still runs, in a directory the author did not mean. They are blocked too.
#
# A `cd` or `pushd` earlier in the command sets OLDPWD, so returning from it is
# fine. Two places look like an earlier `cd` and are not:
# - A heredoc body. It is data, often a script for another host.
# - A subshell. `(cd X; make); cd $OLDPWD` leaves the parent's OLDPWD unset, so
#   what a subshell sets is forgotten at its closing parenthesis. The other
#   direction holds: a subshell inherits what its parent has set.
#
# Known gaps: a `cd` in a quoted string (`bash -c 'cd $OLDPWD'`) is not seen. An
# earlier `cd` counts even if it may not have run (`test -d x && cd x; cd -`) or
# ran in a pipeline or in the background. The `)` of a case pattern is read as
# the end of a subshell, which matters only for a `case` inside one.

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# See block-rg-replace-confusion.py: without this, PYTHONSAFEPATH=1 makes the
# sibling import fail and the harness silently runs the command unguarded.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from shell_tokens import is_separator, strip_heredocs, tokenize  # noqa: E402

# Words after which the next word is again a command, run in the same shell.
PREFIXES = {
    "{",
    "!",
    "if",
    "then",
    "elif",
    "else",
    "while",
    "until",
    "do",
    "time",
    "command",
    "builtin",
}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
CD_OPTION = re.compile(r"^-[LPe@]+$|^--$")
OLDPWD_TARGETS = {"-", "$OLDPWD", "${OLDPWD}"}


def strip_prefix(words: list[str]) -> list[str]:
    """Drop leading keywords, VAR=val assignments and same-shell wrappers."""
    for i, word in enumerate(words):
        if word not in PREFIXES and not ASSIGNMENT.match(word):
            return words[i:]
    return []


def returns_to_oldpwd(args: list[str]) -> bool:
    """True if these `cd` arguments name OLDPWD as the target."""
    # Only the first operand: in `cd - 2>/dev/null` the tokenizer leaves the `2`
    # behind as another one.
    target = next((a for a in args if not CD_OPTION.match(a)), None)
    return target in OLDPWD_TARGETS


def offending(command: str) -> str | None:
    """The first `cd` to an OLDPWD that is still unset, or None."""
    # Whether OLDPWD is set, for the top-level shell and each open subshell.
    oldpwd_set = [False]
    words: list[str] = []
    # The added newline ends the last simple command.
    for tok in [*tokenize(strip_heredocs(command)), "\n"]:
        if not is_separator(tok):
            words.append(tok)
            continue

        simple = strip_prefix(words)
        words = []
        if simple and simple[0] in {"cd", "pushd"}:
            if (
                simple[0] == "cd"
                and not oldpwd_set[-1]
                and returns_to_oldpwd(simple[1:])
            ):
                return " ".join(simple)
            oldpwd_set[-1] = True

        # A separator token can be a run such as `);` or `&&(`.
        for ch in tok:
            if ch == "(":
                oldpwd_set.append(oldpwd_set[-1])
            elif ch == ")" and len(oldpwd_set) > 1:
                oldpwd_set.pop()
    return None


REASON = (
    "Blocked: `{found}` has no earlier `cd` in this command to return from. "
    "Every Bash call starts a new shell, so OLDPWD is unset here, and unquoted "
    "`cd $OLDPWD` silently goes to the home directory. (A `cd` inside `( ... )` "
    "or a heredoc does not set it either.)\n"
    "- Each call already begins in the starting directory: drop this `cd`.\n"
    "- To run somewhere else: `cd` to an absolute path."
)


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return

    command = data.get("tool_input", {}).get("command", "")
    found = offending(command) if command else None
    if not found:
        return

    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": REASON.format(found=found[:120]),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
