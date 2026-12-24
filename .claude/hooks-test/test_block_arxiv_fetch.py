"""Behaviour table for the hook that routes arXiv paper fetches to convert-paper."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import HookRunner, InputHookRunner

HOOK = "block-arxiv-fetch.py"

# URL -> the ID the deny message has to hand to convert-paper.
PAPER_URLS = [
    ("https://arxiv.org/pdf/2409.03108", "2409.03108"),
    ("http://www.arxiv.org/pdf/2409.03108", "2409.03108"),
    ("https://arxiv.org/pdf/2409.03108.pdf", "2409.03108"),
    ("https://arxiv.org/pdf/2409.03108v2", "2409.03108v2"),
    ("https://arxiv.org/html/2409.03108v1#S2", "2409.03108v1"),
    ("https://export.arxiv.org/src/2409.03108", "2409.03108"),
    ("https://arxiv.org/e-print/1203.2523", "1203.2523"),
    ("https://arxiv.org/pdf/hep-th/9711200", "hep-th/9711200"),
    ("https://arxiv.org/pdf/math.AG/0703001v2", "math.AG/0703001v2"),
    ("https://ar5iv.labs.arxiv.org/html/2409.03108", "2409.03108"),
    # Unlike arxiv.org/abs/, these lead to the full text.
    ("https://ar5iv.org/abs/2409.03108", "2409.03108"),
    ("https://ar5iv.labs.arxiv.org/abs/2409.03108", "2409.03108"),
]

OTHER_URLS = [
    # Abstract pages: metadata only, no paper text.
    "https://arxiv.org/abs/2409.03108",
    "http://www.arxiv.org/abs/2409.03108v2",
    "https://export.arxiv.org/abs/hep-th/9711200",
    # convert-paper needs one paper's ID, so it cannot replace any of these.
    "https://arxiv.org/list/quant-ph/new",
    "https://arxiv.org/search/?query=tensor+network&searchtype=all",
    "https://export.arxiv.org/api/query?id_list=2409.03108",
    "https://info.arxiv.org/help/bulk_data.html",
    "https://github.com/ultimatile/arxiv-skills",
    "https://notarxiv.org/pdf/2409.03108",
    "https://example.com/?u=https://arxiv.org/pdf/2409.03108",
]

ALLOWED_COMMANDS = [
    "convert-paper 2409.03108 --output-dir /tmp/x",
    "curl -sL https://arxiv.org/abs/2409.03108",
    "rg -n 'arxiv.org/pdf/2409.03108' notes",
    "echo https://arxiv.org/pdf/2409.03108",
    # The URL belongs to a later command, not to curl.
    "curl https://example.com; echo https://arxiv.org/pdf/2409.03108",
    "curl 'https://export.arxiv.org/api/query?id_list=2409.03108'",
    "git commit -m 'curl https://arxiv.org/pdf/2409.03108'",
]

DENIED_COMMANDS = [
    "curl -sL https://arxiv.org/pdf/2409.03108 -o p.pdf",
    "curl -sL 'https://arxiv.org/html/2409.03108' | head",
    "curl arxiv.org/pdf/2409.03108",
    "curl --url=https://arxiv.org/pdf/2409.03108",
    "cd /tmp && wget https://arxiv.org/e-print/2409.03108",
    'for i in 2409.03108 1203.2523; do curl -LO "https://arxiv.org/pdf/$i"; done',
]


@pytest.mark.parametrize(("url", "arxiv_id"), PAPER_URLS)
def test_paper_url_is_denied_with_its_id(
    deny_reason_for_input: InputHookRunner, url: str, arxiv_id: str
) -> None:
    reason = deny_reason_for_input(HOOK, {"url": url, "prompt": "summarize"})
    assert reason is not None
    assert f"convert-paper {arxiv_id} --output-dir" in reason


@pytest.mark.parametrize("url", OTHER_URLS)
def test_other_url_is_allowed(deny_reason_for_input: InputHookRunner, url: str) -> None:
    assert deny_reason_for_input(HOOK, {"url": url, "prompt": "summarize"}) is None


@pytest.mark.parametrize("command", ALLOWED_COMMANDS)
def test_command_allowed(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert not is_blocked(HOOK, command)


@pytest.mark.parametrize("command", DENIED_COMMANDS)
def test_command_denied(is_blocked: Callable[[str, str], bool], command: str) -> None:
    assert is_blocked(HOOK, command)


def test_every_paper_in_a_command_is_listed(deny_reason: HookRunner) -> None:
    reason = deny_reason(
        HOOK, "curl https://arxiv.org/pdf/2409.03108 https://arxiv.org/pdf/1203.2523"
    )
    assert reason is not None
    assert "convert-paper 2409.03108 " in reason
    assert "convert-paper 1203.2523 " in reason


@pytest.mark.parametrize(
    ("origin", "exempt"),
    [
        ("ssh://git@github.com/ultimatile/arxiv-skills", True),
        ("git@github.com:ultimatile/arxiv-skills.git", True),
        ("https://github.com/ultimatile/arxiv-skills", True),
        ("https://github.com/ultimatile/dotfiles", False),
        ("https://github.com/ultimatile/arxiv-skills-notes", False),
        (None, False),
    ],
)
def test_only_the_arxiv_skills_repo_is_exempt(
    deny_reason: HookRunner, tmp_path: Path, origin: str | None, exempt: bool
) -> None:
    """The directory name plays no part: tmp_path stands in for any checkout."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if origin is not None:
        subprocess.run(
            ["git", "-C", str(tmp_path), "remote", "add", "origin", origin], check=True
        )
    reason = deny_reason(
        HOOK,
        "curl https://arxiv.org/pdf/2409.03108",
        {"CLAUDE_PROJECT_DIR": str(tmp_path)},
    )
    assert (reason is None) == exempt


def test_missing_project_dir_is_not_exempt(
    deny_reason: HookRunner, tmp_path: Path
) -> None:
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path / "gone")}
    assert deny_reason(HOOK, "curl https://arxiv.org/pdf/2409.03108", env) is not None
