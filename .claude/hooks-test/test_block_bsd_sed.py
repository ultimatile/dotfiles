"""Behaviour of the hook that limits local `sed` to the syntax GNU and BSD share.

The hook is an allowlist, so its central promise is about what it lets through:
an accepted call gives the same output in both dialects. SHARED is therefore
checked twice, once against the hook and once by running both seds.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import HookRunner

HOOK = "block-bsd-sed.py"

BSD_SED = Path("/usr/bin/sed")
GNU_SED = shutil.which("gsed")

SAMPLE = (
    "aab\nFoo bar\n  x\ty\na|b\na+b a?b (a) {a}\nsSwWbBdDtrn 12\n"
    'q`q\'q\nsrc/a.b/c-d.rs:12: foo\n# comment\n\n[k] = "v" $x ^y *z\nend\n'
)

# (options, script). Each must pass the hook and agree between the dialects.
SHARED = [
    # Line ranges, the bulk of what agents use sed for.
    ("-n", "1,60p"),
    ("-n", "2p"),
    ("-n", "$p"),
    ("-n", "3,$p"),
    ("-n", "4,2p"),
    ("-n", "1,2p;5,6p"),
    ("-n", "1,2p\n5p"),
    ("-n", "1,2p; 5p;"),
    ("-n", "$="),
    ("", "3q"),
    ("", "$!d"),
    ("", "2,3!d"),
    # Context addresses.
    ("-n", "/Foo/p"),
    ("-n", "/foo/Ip"),
    ("-n", "/Foo/,/q/p"),
    ("-n", "/Foo/,+2p"),
    ("", "/^$/d"),
    ("", "/^#/d;s/a/X/"),
    # Substitution.
    ("", "s/a/X/"),
    ("", "s/a/X/g"),
    ("", "s/a/X/2"),
    ("-n", "s/a/X/gp"),
    ("", "s/foo/X/I"),
    ("", "s/a//"),
    ("", "s/a/[&]/g"),
    ("", "s/a/\\&/g"),
    ("", "s/a/\\n/"),
    ("", "s/a/\\t/"),
    ("", "s/\\t/ /"),
    ("", "s/^/    /"),
    ("", "s/ *$//"),
    ("", "s/\\./X/g"),
    ("", "s/\\[k\\]/X/"),
    ("", "s/\\$x/X/"),
    ("", "s/\\*z/X/"),
    ("", "s/a+b/X/"),
    ("", "s/a|b/X/"),
    ("", "s/\\/a/X/"),
    ("", "s/.*\\///"),
    ("", "s|.*/||"),
    ("", "s#src/#X/#"),
    ("", "s,/,X,g"),
    ("", "s/[^/]*$//"),
    ("", "s/[[:space:]]*$//"),
    ("", "s/[a-c]/X/g"),
    ("", "s/[]a]/X/g"),
    ("", "s/\\(a\\)\\1/[\\1]/"),
    ("", "s/a\\{2\\}/X/"),
    ("", "s/^\\([^:]*\\):.*/\\1/"),
    # Extended regexes.
    ("-E", "s/a+/X/g"),
    ("-r", "s/a+/X/g"),
    ("-nE", "s/(a|F)o?/[\\1]/gp"),
    ("-E", "s/a{2}/X/"),
    ("-E", "s/\\+|\\?|\\|/X/g"),
    ("-E", "s/\\(a\\)/X/"),
    ("-E", "s/\\{a\\}/X/"),
    ("-E", "s/^([^:]+):([0-9]+):/\\2 \\1/"),
]

# Calls outside the shared syntax. Not a list of the differences (there is no
# complete one); it pins that the allowlist does not quietly widen.
DENIED = [
    # In-place editing takes its suffix differently.
    "sed -i 's/a/b/' f",
    "sed -i '' 's/a/b/' f",
    "sed -i.bak 's/a/b/' f",
    "sed -I '' 's/a/b/' f",
    "sed -ni '1p' f",
    "sed -i -e 's/a/b/' f",
    "sed --in-place 's/a/b/' f",
    # Other options that are not shared, or whose value cannot be checked.
    "sed --quiet 1p f",
    "sed -s 1p f",
    "sed -z 's/a/b/' f",
    "sed -f script.sed f",
    "sed 1p f -n",
    # Escapes that BSD sed reads as something else without an error.
    r"sed 's/\s*$//' f",
    r"sed 's/\w/X/' f",
    r"sed 's/\bfoo\b/X/' f",
    r"sed 's/\<foo\>/X/' f",
    r"sed 's/a\+/X/' f",
    r"sed 's/a\|b/X/' f",
    r"sed 's|a\|b|X|' f",
    r"sed 's/a/\U&/' f",
    r"sed 's/[\n]/X/' f",
    r"sed -E 's/(a)\1/X/' f",
    r"sed -E 's/\s+/X/' f",
    # Addresses and commands.
    "sed '0,/a/d' f",
    "sed '1~2d' f",
    "sed '1a foo' f",
    "sed -n '1{p}' f",
    "sed 's/a/X/2g' f",
    "sed 's/a/X/w out' f",
    r"sed ':a;N;$!ba;s/\n/,/g' f",
    # One bad script among several, and a script the hook cannot see.
    "sed -e 1d -e '1a foo' f",
    'sed "$script" f',
    # Here `$` is the last line and `l` a command whose output differs.
    "sed -n '$l' f",
    'sed -n "\\$l" f',
    # Every way a local sed is reached.
    "cat f | sed -i 's/a/b/'",
    "cd x && sed -i 's/a/b/' f",
    "LC_ALL=C sed -i 's/a/b/' f",
    "sudo sed -i 's/a/b/' f",
    "/usr/bin/sed -i 's/a/b/' f",
    "rg -l a . | xargs sed -i 's/a/b/'",
    "find . -name '*.md' -exec sed -i 's/a/b/' {} +",
    "fd -e md -x sed -i 's/a/b/'",
    "sed -n 1,5p f; sed -i 's/a/b/' f",
    "fd -e md | xargs -0 -n 1 -I {} sed -i 's/a/b/' {}",
    "fd -e md | xargs -0n1 sudo sed -i 's/a/b/'",
    "find . -exec grep -q a {} \\; -exec sed -i 's/a/b/' {} +",
    "if true; then sed -i 's/a/b/' f; fi",
    "x=$(sed -i 's/a/b/' f)",
    "echo \"$(sed -i 's/a/b/' f)\"",
    "echo $#; sed -i 's/a/b/' f",
    "echo ${x#a}; sed -i 's/a/b/' f",
    "cat <<EOF\n$(sed -i 's/a/b/' f)\nEOF",
    # Redefining the name, which makes a later `sed` do something else.
    "sed() { :; }; awk 1 f",
    'sed() { gsed "$@"; }',
    'function sed { command gsed "$@"; }',
]

ALLOWED = [
    # Several uses on one line, as agents write them.
    "cd x; sed -n 1,60p a; rg -n pat src; sed -n '80,95p' b 2>/dev/null",
    "cat f | sed -n 1,60p | head",
    "find . -name '*.md' -exec sed -n 1,5p {} +",
    "fd -e md | xargs sed -n 1,5p",
    "sed -n -e 1p -e 3p f",
    "sed -ne 1p f",
    "sed -n -- 1p f",
    # Line numbers computed by the shell.
    'sed -n "${n},$((n + 20))p" f',
    'sed -n "$l,$((l+10))p" f',
    'sed -n "$2,$3p" "$1"',
    "sed -n ${n}p f",
    # Tools with a fixed dialect, and sed as data.
    r"gsed -i 's/\s*$//' f",
    "sd a b f",
    "rg 'sed -i' .",
    "which sed",
    "command -v sed",
    "cat <<'EOF'\nsed -i 's/a/b/' f\nEOF",
    "cat <<\\EOF\nsed -i x\nEOF",
    "cat <<'E-F'\nsed -i x\nE-F",
    # sed as an argument of a command that xargs or find runs.
    "fd -e sh | xargs rg -n sed",
    "fd -e sh | xargs -I {} rg sed {}",
    "find . -exec rg sed {} +",
    # sed inside a string, after text that is easy to misread: a `#` inside a
    # word is no comment, and `\'` does not end a `$'...'` string.
    "fd . | xargs rg foo; echo $'it\\'s' 'use sed -i here'",
    "fd . | xargs rg foo; echo a#1 'x\nuse sed -i here'",
    "fd . | xargs rg foo; echo ${x#a} 'x\nuse sed -i here'",
    "git commit -m \"$(cat <<'EOF'\nit's\n\nsed -i is blocked\nEOF\n)\"",
    # sed as an argument after something that looks like a command boundary.
    "rg -F '|' sed -i",
    "echo \\; sed -i",
    "echo $(date) sed -i",
    # sed as an array element, a case label, or a redirection target.
    "x=(sed awk)",
    "x=(\nawk\nsed\n)",
    "case $t in\n  sed) echo hi ;;\nesac",
    "cat < sed",
    # Remote sed is GNU sed.
    r"ssh hpc sed -i 's/\s*$//' f",
    r"crewster exec sed -i 's/\s*$//' f",
]


def quoted(script: str) -> str:
    return "'" + script.replace("'", "'\\''") + "'"


@pytest.mark.parametrize(("options", "script"), SHARED)
def test_shared_syntax_is_allowed(
    is_blocked: Callable[[str, str], bool], options: str, script: str
) -> None:
    assert not is_blocked(HOOK, f"sed {options} {quoted(script)} f")


@pytest.mark.skipif(
    GNU_SED is None or not BSD_SED.exists(), reason="needs both BSD sed and gsed"
)
@pytest.mark.parametrize(("options", "script"), SHARED)
def test_shared_syntax_agrees_between_dialects(options: str, script: str) -> None:
    def run(sed: str) -> str:
        return subprocess.run(
            [sed, *options.split(), script],
            input=SAMPLE,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    assert GNU_SED is not None
    assert run(str(BSD_SED)) == run(GNU_SED)


@pytest.mark.parametrize("command", ALLOWED)
def test_allowed(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert not is_blocked(HOOK, command)


@pytest.mark.parametrize("command", DENIED)
def test_denied(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert is_blocked(HOOK, command)


def test_reason_names_the_argument_and_the_alternatives(
    deny_reason: HookRunner,
) -> None:
    reason = deny_reason(HOOK, r"sed 's/\s*$//' f")
    assert reason is not None
    assert r"s/\s*$//" in reason
    for tool in ("Edit", "sd", "gsed"):
        assert tool in reason


def test_reason_for_a_function_says_to_drop_the_definition(
    deny_reason: HookRunner,
) -> None:
    """Agents define `sed() { :; }` without calling it, so the advice on how to
    replace a sed call would not fit.
    """
    reason = deny_reason(HOOK, "sed() { :; }; awk 1 f")
    assert reason is not None
    assert "function" in reason
    assert "gsed" in reason
