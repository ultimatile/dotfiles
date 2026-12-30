"""Behaviour table for the hook that blocks `cd` back to an unset OLDPWD."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import HookRunner

HOOK = "block-oldpwd-cd.py"

DENIED_COMMANDS = [
    # Every spelling of the return.
    "cd $OLDPWD",
    "cd ${OLDPWD}",
    'cd "$OLDPWD"',
    'cd "${OLDPWD}"',
    "cd -",
    "cd -P $OLDPWD",
    "cd -- -",
    "cd - >/dev/null",
    "cd - 2>/dev/null; ls",
    # Every way a `cd` is reached.
    "cd $OLDPWD; crewster sync --push --project-dir .",
    "make && cd $OLDPWD && ls",
    "make\ncd $OLDPWD\nls",
    "if true; then cd -; fi",
    "{ cd -; ls; }",
    "X=1 command cd -",
    # The `cd` comes too late.
    "cd $OLDPWD; cd build",
    # The shape of the accident: the only earlier `cd` is in a script written
    # for another host.
    "cat > job.sh <<'E'\ncd \"$HOME/proj\" || exit 1; make\nE\n"
    "cat a.toml; cd $OLDPWD; crewster sync --push --project-dir .",
    # A `cd` in a subshell does not set the parent's OLDPWD.
    "(cd build; make); cd $OLDPWD",
    "(cd build && make) && cd -",
    "d=$(cd build && pwd); cd $OLDPWD",
    'd="$(cd build && pwd)"; cd $OLDPWD',
    "(cd a; (cd b; ls)); cd -",
    "(cd $OLDPWD; ls)",
    # Text that mentions `cd` is not a `cd`.
    "echo cd build; cd -",
    "git commit -m 'cd build; make'; cd -",
    "ssh hpc cd build; cd -",
    "# cd build\ncd -",
]

ALLOWED_COMMANDS = [
    # Returning from a `cd` in the same shell.
    "cd build && make; cd - >/dev/null; git status",
    "cd build; make; cd $OLDPWD; ls",
    'cd build; make; cd "${OLDPWD}"; ls',
    "cd build\nmake\ncd -\nls",
    "pushd build; make; cd -",
    "cd; ls; cd -",
    "if test -d build; then cd build; make; cd -; fi",
    "for d in a b; do cd $d; make; cd -; done",
    "{ cd build; make; }; cd -",
    "cat > f <<'E'\ntext\nE\ncd build; make; cd -",
    # Within one subshell, and into a subshell from its parent.
    "(cd build; make; cd -; ls)",
    "cd build; (cd -; ls)",
    "cd build; (cd sub; make); cd -",
    # Other targets.
    "cd build",
    "cd /abs/path && ls",
    "cd ${OLDPWD:-/tmp}",
    # Text, not a command.
    "echo $OLDPWD",
    "rg -n 'cd $OLDPWD' .",
    "cat > notes.md <<'E'\ncd $OLDPWD\nE",
    "git commit -m 'block cd -'",
    "git switch -",
]


@pytest.mark.parametrize("command", DENIED_COMMANDS)
def test_command_denied(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert is_blocked(HOOK, command)


@pytest.mark.parametrize("command", ALLOWED_COMMANDS)
def test_command_allowed(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert not is_blocked(HOOK, command)


def test_reason_gives_the_cause_and_the_alternatives(deny_reason: HookRunner) -> None:
    reason = deny_reason(HOOK, "make; cd $OLDPWD; ls")
    assert reason is not None
    assert "`cd $OLDPWD`" in reason
    assert "new shell" in reason
    assert "starting directory" in reason
    assert "absolute path" in reason
