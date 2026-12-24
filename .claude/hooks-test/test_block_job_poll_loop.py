"""Behaviour table for the hook that routes job-polling loops to crewster wait."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import HookRunner

HOOK = "block-job-poll-loop.py"

QUEUE_LOOP = (
    "until [ -z \"$(ssh hpc 'squeue -h -j 1' 2>/dev/null)\" ]; do sleep 90; done"
)

DENIED_COMMANDS = [
    QUEUE_LOOP,
    f"{QUEUE_LOOP}; ssh hpc 'sacct -j 1 -X -n'",
    "until s=$(ssh -o BatchMode=yes hpc 'squeue -h -j 1; echo ok') "
    '&& [ "$s" = ok ]; do sleep 60; done',
    # Waits for the job through its log instead of the queue.
    "until ssh hpc 'grep -q \"tests passed\" out/ctest.log'; do sleep 30; done",
    'while true; do s=$(ssh hpc "squeue -h -j 1"); case "$s" in *RUNNING*) ;; '
    "*) exit 0;; esac; sleep 120; done",
    "while squeue -h -j 1 | grep -q .; do sleep 10; done",
    "for i in 1 2 3; do crewster status 1; sleep 60; done",
    'while crewster exec "squeue -h -j 1" | grep -q .; do sleep 60; done',
    # crewster wait retries by itself.
    "until crewster wait 1 | rg -q finished; do sleep 300; done",
    # The loop itself runs on the cluster.
    "ssh hpc 'while squeue -h -j 1 | grep -q .; do sleep 10; done'",
    "crewster exec 'until test -f out/done; do sleep 10; done'",
    "bash -c 'until ssh hpc test -f done; do sleep 10; done'",
    "cd proj  # the project\nuntil ssh hpc test -f done\ndo\n  sleep 10\ndone",
]

ALLOWED_COMMANDS = [
    "crewster wait 1",
    "for id in 1 2; do crewster wait $id; done",
    "crewster submit -s job.sh; sleep 20; ssh hpc 'squeue --me'",
    # Spacing out submissions is not waiting.
    "for f in a b; do crewster submit -s $f.sh; sleep 2; done",
    "until test -s out.log; do sleep 30; done",
    "until curl -sf localhost:8080; do sleep 1; done; ssh hpc uptime",
    # The loop is local; the cluster command belongs to another one.
    "(while true; do date >> u.csv; sleep 1; done) & crewster exec 'squeue --me'",
    # The sleep belongs to the remote script, not to the loop.
    "for h in a b; do ssh $h 'sleep 2; uptime'; done",
    # Text, not a command.
    "git commit -m 'drop until ssh hpc squeue; do sleep 60; done'",
    "cat > notes.md <<'EOF'\nwhile ssh hpc squeue; do sleep 5; done\nEOF",
    "rg -n 'while.*squeue.*sleep' src",
]


@pytest.mark.parametrize("command", DENIED_COMMANDS)
def test_command_denied(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert is_blocked(HOOK, command)


@pytest.mark.parametrize("command", ALLOWED_COMMANDS)
def test_command_allowed(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert not is_blocked(HOOK, command)


@pytest.mark.parametrize(
    "command",
    [f"{QUEUE_LOOP}  # SKIP:crewster-wait", f"# SKIP:crewster-wait\n{QUEUE_LOOP}"],
)
def test_skip_comment_lets_the_loop_through(
    is_blocked: Callable[[str, str], bool], command: str
) -> None:
    assert not is_blocked(HOOK, command)


def test_message_names_the_replacement_and_the_skip_comment(
    deny_reason: HookRunner,
) -> None:
    reason = deny_reason(HOOK, QUEUE_LOOP)
    assert reason is not None
    assert "crewster wait ID" in reason
    assert "# SKIP:crewster-wait" in reason
