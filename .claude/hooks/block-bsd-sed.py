#!/usr/bin/env -S uv run --no-project --script
# /// script
# requires-python = ">=3.11"
# ///
# PreToolUse hook: allow local `sed` only in the syntax GNU and BSD sed share.
#
# Agents write sed from mixed habits: sometimes GNU (`sed -i 's/a/b/' f`, `\s`,
# `\+`), sometimes macOS-aware BSD (`sed -i '' ...`). Whichever dialect the local
# `sed` is, one of the two habits breaks — and some breakages are silent: BSD sed
# does not error on `\s`, it just stops matching, and `sed -i -e ...` leaves
# `f-e` backup files behind. Aliasing sed to gsed was tried and removed for the
# mirror-image reason: it broke the BSD-aware calls.
#
# The check is an allowlist. The differences between the dialects have no
# complete list to deny from, while the part agents need from both is small:
# line ranges, simple addresses, p/d/q/=, and s with plain regexes. SCRIPT below
# is that part; anything it does not parse is denied and routed to tools whose
# dialect is fixed (`sd`, `gsed`). To extend it, add the spelling to the test
# that runs accepted scripts through both seds and compares the output.
#
# Remote execution is exempt. A command that runs through `ssh` or
# `crewster exec` (an ssh wrapper for HPC login nodes) runs sed on a Linux host,
# where it is GNU sed and sd/gsed are usually unavailable. The exemption covers
# the whole command line, not just the ssh arguments, as a fallback for input
# the heredoc stripping below fails to parse.
#
# Only command positions count, so `rg sed`, `which sed` or `man sed` pass, and
# heredoc bodies are dropped before tokenizing: they are data (a commit message
# line starting with "sed ..."), but the tokenizer would read each line as a
# command.
# Known gap: sed hidden in a quoted string (`bash -c 'sed ...'`) or in a heredoc
# fed to a local shell (`bash <<'EOF' ... EOF`) is not seen, and a shell
# variable inside an s command is read as literal text.

from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

# See block-rg-replace-confusion.py: without this, PYTHONSAFEPATH=1 makes the
# sibling import fail and the harness silently runs the command unguarded.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from shell_tokens import is_separator, strip_heredocs, tokenize  # noqa: E402

# Prefix commands that run their argument as a command: the token after them
# (and after their flags / VAR=val / duration args) is again a command position.
WRAPPERS = {
    "sudo",
    "env",
    "time",
    "nohup",
    "command",
    "exec",
    "nice",
    "timeout",
    "stdbuf",
}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
DURATION = re.compile(r"^\d+(\.\d+)?[smhd]?$")

# Flags after which find / fd take a command to run per match.
EXEC_FLAGS = {
    "find": {"-exec", "-execdir", "-ok", "-okdir"},
    "fd": {"-x", "--exec", "-X", "--exec-batch"},
}


# --- The shared syntax, as regexes over the script text ---

# A bracket expression, without backslashes: `[\n]` differs between the dialects.
BRACKET = r"\[\^?\]?(?:\[:[a-z]+:\]|[^\]\[\\\n])*\]"
# Backslash escapes that mean the same in both dialects.
LITERAL = r"\\[.*\[\]^$/\\nt-]"
NUMBER = r"[1-9][0-9]*"


def regex_syntax(extended: bool, delim: str) -> str:
    """A non-empty sed regex between `delim`s."""
    d = re.escape(delim)
    if extended:
        # `\1` in the regex is missing on purpose: BSD does not take it under -E.
        plain = rf"[^\\\[\n*+?{{}}{d}]"
        atom = rf"(?:{BRACKET}|{LITERAL}|\\[(){{}}+?|]|{plain})"
        repeat = r"(?:[*+?]|\{[0-9]+(?:,[0-9]*)?\})"
    else:
        plain = rf"[^\\\[\n*{d}]"
        atom = rf"(?:{BRACKET}|{LITERAL}|\\[()1-9]|{plain})"
        repeat = r"(?:\*|\\\{[0-9]+(?:,[0-9]*)?\\\})"
    return rf"(?:{atom}{repeat}?)+"


def script_syntax(extended: bool) -> re.Pattern[str]:
    """A whole sed script: commands separated by `;` or newlines."""
    context = rf"/{regex_syntax(extended, '/')}/I?"
    # A line number may come from the shell: `${n}` or `$((n + 1))`.
    line = rf"(?:{NUMBER}|\$\{{\w+\}}|\$\(\([^()]*\)\))"
    address = rf"(?:{line}|\$|{context})"
    addresses = rf"(?:{address}(?:,[ ]*(?:{address}|\+{NUMBER}))?[ ]*(?:![ ]*)?)?"
    flags = rf"(?:[gpiI]{{0,3}}|{NUMBER}[piI]{{0,2}})"
    substitutions = []
    for delim in "/|#,@:%":
        d = re.escape(delim)
        new = rf"(?:[^\\\n{d}]|\\[1-9&\\nt/])*"
        substitutions.append(rf"s{d}{regex_syntax(extended, delim)}{d}{new}{d}{flags}")
    command = rf"{addresses}(?:[pdq=]|{'|'.join(substitutions)})"
    return re.compile(rf"\s*{command}[ ]*(?:[;\n]\s*{command}[ ]*)*[;\s]*")


SCRIPT = {extended: script_syntax(extended) for extended in (False, True)}


def segments(command: str) -> list[list[str]]:
    """Split a command line into simple commands at separator tokens."""
    out: list[list[str]] = [[]]
    for tok in tokenize(strip_heredocs(command)):
        if is_separator(tok):
            out.append([])
        else:
            out[-1].append(tok)
    return [seg for seg in out if seg]


def strip_prefix(seg: list[str]) -> list[str]:
    """Drop leading VAR=val assignments and wrapper commands with their args."""
    i, n = 0, len(seg)
    while i < n:
        tok = seg[i]
        if ASSIGNMENT.match(tok):
            i += 1
        elif PurePosixPath(tok).name in WRAPPERS:
            i += 1
            while i < n and (
                seg[i].startswith("-")
                or ASSIGNMENT.match(seg[i])
                or DURATION.match(seg[i])
            ):
                i += 1
        else:
            break
    return seg[i:]


def name(tok: str) -> str:
    return PurePosixPath(tok).name


def is_remote(seg: list[str]) -> bool:
    """True for `ssh ...` and `crewster exec ...`."""
    if not seg:
        return False
    head = name(seg[0])
    if head == "ssh":
        return True
    if head == "crewster":
        positional = [t for t in seg[1:] if not t.startswith("-")]
        return bool(positional) and positional[0] == "exec"
    return False


def sed_args(seg: list[str]) -> list[str] | None:
    """Arguments of the sed this simple command runs, directly or via
    xargs/find/fd. None if it runs no sed.
    """
    if not seg:
        return None
    head = name(seg[0])
    if head == "sed":
        return seg[1:]
    if head == "xargs":
        for k, tok in enumerate(seg[1:], start=1):
            if name(tok) == "sed":
                return seg[k + 1 :]
        return None
    flags = EXEC_FLAGS.get(head, set())
    for k, tok in enumerate(seg):
        if tok in flags:
            rest = strip_prefix(seg[k + 1 :])
            if rest and name(rest[0]) == "sed":
                return rest[1:]
    return None


def unshared(args: list[str]) -> str | None:
    """The first argument of a sed call that is outside the shared syntax."""
    extended = False
    scripts: list[str] = []
    operands: list[str] = []
    it = iter(args)
    for tok in it:
        if tok == "--" and not operands:
            operands.extend(it)
        elif not tok.startswith("-"):
            operands.append(tok)
        elif operands or not re.fullmatch(r"-[nEr]+|-[nEr]*e.*", tok, re.DOTALL):
            # An option after an operand is an option to GNU, a file to BSD.
            return tok
        else:
            cluster, e, attached = tok[1:].partition("e")
            extended = extended or "E" in cluster or "r" in cluster
            if e:
                scripts.append(attached or next(it, ""))
    if not scripts:
        if not operands:
            return "sed without a script"
        scripts = operands[:1]
    for script in scripts:
        if not SCRIPT[extended].fullmatch(script):
            return script
    return None


def offending(command: str) -> str | None:
    """The first unshared argument given to a local sed, or None."""
    segs = [strip_prefix(s) for s in segments(command)]
    if any(is_remote(s) for s in segs):
        return None
    for seg in segs:
        args = sed_args(seg)
        found = unshared(args) if args is not None else None
        if found:
            return found
    return None


# Listed by purpose, not inferred from the command: the agent knows its purpose,
# and the options shown here are the ones it picks from.
REASON = (
    "Blocked: local `sed` may only use syntax that GNU and BSD sed share, and "
    "this is not known to be: {found}\n"
    "Pick by purpose:\n"
    "- Edit one file: Edit\n"
    "- Substitute across files or in a pipeline: `sd 'pat' 'rep' [files...]`\n"
    "- Keep the sed script, in GNU dialect: `gsed`\n"
    "Line ranges (`sed -n 1,60p f`) and plain `s/a/b/` are fine."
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
