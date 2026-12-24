# .claude

## In-house tools

`settings.json` and the hooks call these tools of mine. Each repository's README
has install instructions.

| Tool | Used by |
| --- | --- |
| [`typst-cjk-latin-space-remover`](https://github.com/ultimatile/cjk-space-formatter/tree/main/crates/typst-cjk-latin-space-remover) | the `PostToolUse` hook in `settings.json`, which removes CJK–Latin spaces from every `.typ` file Claude edits |
| [`gh-post`](https://github.com/ultimatile/gh-post) | `hooks/deny-gh-direct-body.sh`, which blocks `gh` calls that pass an issue or PR body directly and points Claude to `gh-post` |
| [`convert-paper`](https://github.com/ultimatile/arxiv-skills/tree/main/skills/arxiv-doc-builder) | `hooks/block-arxiv-fetch.py`, which blocks fetching the text of arXiv papers directly and points Claude to `convert-paper` |
| [`crewster`](https://github.com/ultimatile/crewster) | `hooks/block-job-poll-loop.py`, which blocks hand-written sleep loops that poll a cluster and points Claude to `crewster wait` |
