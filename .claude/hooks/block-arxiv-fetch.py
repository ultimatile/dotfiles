#!/usr/bin/env -S uv run --no-project --script
# /// script
# requires-python = ">=3.11"
# ///
# PreToolUse hook: deny fetching an arXiv paper's text and route to convert-paper.
#
# WebFetch hands the page to a small model and returns its summary, so equations
# and details are lost. `convert-paper` (from arxiv-doc-builder) converts the
# LaTeX source to a local Markdown file that can be read in full and searched.
#
# curl / wget are covered as well, because they are the obvious next try after a
# denied WebFetch.
#
# Only URLs that name one paper are denied. Search results, listings, the API and
# help pages pass: convert-paper takes a paper ID and cannot replace them.
# arxiv.org/abs/ passes too: it holds only the metadata and abstract, for which a
# full conversion is excessive, and going on to pdf / html is still denied. The
# abs path on ar5iv is denied, because it leads to the full text.
#
# Sessions in the arxiv-skills repository are exempt: it develops convert-paper
# itself, so checking what arXiv serves is part of the work there.
#
# Known gap: a URL inside a quoted script (`bash -c 'curl ...'`, `python -c ...`)
# or reached through a redirect (doi.org) is not seen.

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

# See block-rg-replace-confusion.py: without this, PYTHONSAFEPATH=1 makes the
# sibling import fail and the harness silently runs the command unguarded.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from shell_tokens import invocations  # noqa: E402

DOWNLOADERS = {"curl", "wget"}

# Matched against the origin URL, not the directory name, so that worktrees and
# extra clones under other names (arxiv-skills-62) are exempt too.
EXEMPT_ORIGIN = re.compile(r"[/:]ultimatile/arxiv-skills(?:\.git)?/?$")

# Matched from the start of a URL, so a paper URL inside another site's query
# string does not count. The subdomain part covers www., export. and
# ar5iv.labs.arxiv.org. The ID is new-style (2401.12345), legacy
# (hep-th/9711200, math.AG/0703001), or a shell variable, as in
# `for i in ...; do curl https://arxiv.org/pdf/$i; done`.
PAPER_URL = re.compile(
    r"(?:https?://)?(?:[\w-]+\.)*(?:arxiv|ar5iv)\.org(?::\d+)?/+"
    r"(?:abs|pdf|html|src|e-print|format|ps)/+"
    r"(?:(?P<id>(?:\d{4}\.\d{4,5}|[a-z][a-z.-]*/\d{7})(?:v\d+)?)|\$)",
    re.IGNORECASE,
)

# Excludes ar5iv.labs.arxiv.org, whose abs path is not an abstract page.
ABSTRACT_PAGE = re.compile(
    r"(?:https?://)?(?:(?:www|export)\.)?arxiv\.org(?::\d+)?/+abs/", re.IGNORECASE
)


def paper_id(url: str) -> str | None:
    """The arXiv ID whose text a URL points at, or None if it points at none.

    A paper URL whose ID is a shell variable yields the placeholder ARXIV_ID.
    """
    url = url.strip().strip("'\"").removeprefix("--url=")
    m = PAPER_URL.match(url)
    if m is None or ABSTRACT_PAGE.match(url):
        return None
    return m.group("id") or "ARXIV_ID"


def requested_papers(tool_input: dict[str, object]) -> list[str]:
    """Distinct arXiv IDs this tool call would download, in order."""
    urls: list[str] = []
    url = tool_input.get("url")
    if isinstance(url, str):
        urls.append(url)
    command = tool_input.get("command")
    if isinstance(command, str):
        for _, args in invocations(command, DOWNLOADERS):
            urls.extend(args)
    return list(dict.fromkeys(i for i in map(paper_id, urls) if i))


def in_exempt_repo(cwd: object) -> bool:
    """True if the session's project is a checkout of an exempt repository.

    CLAUDE_PROJECT_DIR is where the session was started; the hook input's cwd is
    the fallback. Any failure to find an origin means "not exempt".
    """
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    if not isinstance(project, str) or not project:
        return False
    try:
        proc = subprocess.run(
            ["git", "-C", project, "config", "--get", "remote.origin.url"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return EXEMPT_ORIGIN.search(proc.stdout.strip()) is not None


REASON = (
    "Blocked: do not fetch the text of arXiv papers directly. Convert the "
    "paper to Markdown with `convert-paper` (arxiv-doc-builder) in Bash, then Read "
    "the file named on its `Output:` line:\n"
    "{commands}\n"
    "- DIR: an absolute path. The default is the current directory, so without "
    "it the files land in the project; use the scratchpad unless the user wants "
    "to keep them.\n"
    "- Several papers: one run at a time, 3 seconds apart (arXiv API limit).\n"
    "- If you need only the title, authors or abstract, fetch "
    "https://arxiv.org/abs/ID instead; that is allowed.\n"
    "- If you have no Bash tool, stop and report this message to your caller.\n"
    "- If convert-paper fails, act on what its output says; do not fetch the "
    "text another way."
)


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return

    papers = requested_papers(data.get("tool_input", {}))
    if not papers or in_exempt_repo(data.get("cwd")):
        return

    commands = "\n".join(f"    convert-paper {i} --output-dir DIR" for i in papers)
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": REASON.format(commands=commands),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
