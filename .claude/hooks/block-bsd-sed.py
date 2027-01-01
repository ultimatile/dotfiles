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
# the whole command line, not just the ssh arguments.
#
# Only a sed that runs counts, not the word in an argument, a string, an array or
# a case label. Telling these apart takes a real shell parser, so this hook reads
# the syntax tree of `shfmt` instead of using shell_tokens.py.
#
# Defining a function named sed is denied as well. Agents react to a denied sed
# with `sed() { :; }` or `sed() { gsed "$@"; }`, and either one makes a later
# `sed` in the command do something other than what it says.
#
# Known gaps: sed in a script passed as a string (`bash -c 'sed ...'`) or as a
# heredoc (`bash <<'EOF' ... EOF`) is not seen, a shell variable inside an s
# command is read as literal text, and a command shfmt cannot parse is let
# through.

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import PurePosixPath
from typing import Any

# A node of shfmt's JSON syntax tree. Any: the fields depend on the node type.
Node = dict[str, Any]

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

# xargs options that take a value, which is the next argument unless attached.
XARGS_VALUE_LETTER = re.compile(r"[adEIJLnPRSs]")
XARGS_VALUE_LONG = {
    "--arg-file",
    "--delimiter",
    "--max-args",
    "--max-chars",
    "--max-procs",
    "--process-slot-var",
}


# --- The shared syntax, as regexes over the script text ---

# A bracket expression, without backslashes: `[\n]` differs between the dialects.
BRACKET = r"\[\^?\]?(?:\[:[a-z]+:\]|[^\]\[\\\n])*\]"
# Backslash escapes that mean the same in both dialects.
LITERAL = r"\\[.*\[\]^$/\\nt-]"
NUMBER = r"[1-9][0-9]*"
# A plain shell variable, as word_text() writes it. Marked with NULs, which no
# command line contains, because `$l` in the script text is also sed for "the `l`
# command on the last line".
VARIABLE = r"\x00(\w+)\x00"
# The fields of a `$x` or `${x}` node; `${x#a}` and the like have more.
PLAIN_VARIABLE_FIELDS = {"Type", "Pos", "End", "Dollar", "Rbrace", "Short", "Param"}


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
    # A line number may come from the shell: `$n` or `$((n + 1))`.
    line = rf"(?:{NUMBER}|{VARIABLE}|\$\(\([^()]*\)\))"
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


def syntax_tree(command: str) -> Node | None:
    """The command parsed by shfmt, or None if it is not valid bash."""
    # A missing shfmt raises on purpose: the harness then reports a hook error,
    # where returning None would turn the guard off without a word.
    done = subprocess.run(
        ["shfmt", "-ln", "bash", "--to-json"],
        input=command.encode(),
        capture_output=True,
        check=False,
    )
    return json.loads(done.stdout) if done.returncode == 0 else None


def nodes(tree: Node) -> Iterator[Node]:
    """Every node of the tree, in the order of the source."""
    stack: list[Any] = [tree]  # Any: nodes, lists of nodes and plain values
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            yield item
            stack.extend(reversed(item.values()))
        elif isinstance(item, list):
            stack.extend(reversed(item))


def word_text(parts: list[Node], source: bytes, quoted: bool = False) -> str:
    """A word as the command receives it. A plain variable becomes VARIABLE, any
    other expansion stays as written.
    """
    out = ""
    for part in parts:
        match part["Type"]:
            case "Lit":
                escaped = r'\\([$`"\\])' if quoted else r"\\(.)"
                out += re.sub(escaped, r"\1", part["Value"], flags=re.DOTALL)
            case "SglQuoted" if not part.get("Dollar"):
                out += part.get("Value", "")
            case "DblQuoted":
                out += word_text(part.get("Parts", []), source, quoted=True)
            case "ParamExp" if part.keys() <= PLAIN_VARIABLE_FIELDS:
                out += f"\0{part['Param']['Value']}\0"
            case _:
                # shfmt leaves an offset of 0 out.
                start = part["Pos"].get("Offset", 0)
                out += source[start : part["End"]["Offset"]].decode()
    return out


def strip_prefix(seg: list[str]) -> list[str]:
    """Drop leading VAR=val assignments and wrapper commands with their args."""
    i, n = 0, len(seg)
    while i < n:
        tok = seg[i]
        if ASSIGNMENT.match(tok):
            i += 1
        elif name(tok) == "command" and seg[i + 1 : i + 2] in (["-v"], ["-V"]):
            return []  # looks the command up instead of running it
        elif name(tok) in WRAPPERS:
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


def xargs_command(args: list[str]) -> list[str]:
    """The command xargs runs, without xargs' own options."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        tok = args[i]
        i += 1
        if tok == "--":
            break
        if tok.startswith("--"):
            takes_next = tok in XARGS_VALUE_LONG
        else:
            # In a cluster, what follows the first such letter is its value.
            letter = XARGS_VALUE_LETTER.search(tok)
            takes_next = letter is not None and letter.end() == len(tok)
        i += takes_next
    return args[i:]


def sed_calls(seg: list[str]) -> Iterator[list[str]]:
    """Arguments of each sed this simple command runs, directly or via
    xargs/find/fd.
    """
    seg = strip_prefix(seg)
    if not seg:
        return
    head = name(seg[0])
    if head == "sed":
        yield seg[1:]
    elif head == "xargs":
        yield from sed_calls(xargs_command(seg[1:]))
    elif head in EXEC_FLAGS:
        for k, tok in enumerate(seg):
            if tok in EXEC_FLAGS[head]:
                rest = seg[k + 1 :]
                end = rest.index(";") if ";" in rest else len(rest)
                yield from sed_calls(rest[:end])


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


def denial(command: str) -> str | None:
    """Why this command line is denied, or None."""
    # Most commands never mention sed; spare them the parse.
    tree = syntax_tree(command) if "sed" in command else None
    if tree is None:
        return None

    source = command.encode()
    segs: list[list[str]] = []
    defines_sed = False
    for node in nodes(tree):
        match node.get("Type"):
            case "CallExpr":
                words = node.get("Args", [])
                segs.append([word_text(w["Parts"], source) for w in words])
            case "FuncDecl":
                defines_sed = defines_sed or node["Name"]["Value"] == "sed"
            case _:
                pass

    if any(is_remote(strip_prefix(seg)) for seg in segs):
        return None
    if defines_sed:
        return FUNCTION_REASON
    for seg in segs:
        for args in sed_calls(seg):
            if found := unshared(args):
                found = re.sub(VARIABLE, r"${\1}", found)
                return REASON.format(found=found[:120])
    return None


FUNCTION_REASON = (
    "Blocked: do not define a function named `sed`. If nothing in the command "
    "calls `sed`, just leave the definition out. To run GNU sed, call `gsed`."
)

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
    reason = denial(command)
    if reason is None:
        return

    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )


if __name__ == "__main__":
    main()
