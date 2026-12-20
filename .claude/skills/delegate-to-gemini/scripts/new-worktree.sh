#!/usr/bin/env bash
# usage: new-worktree.sh WORKDIR NAME BRANCH [BASE]   (run it inside the repository)
# Creates WORKDIR/wt-NAME on the new branch BRANCH, cut from BASE (default: origin's default
# branch, fetched first), and the folders the other scripts use. The checkout it is run from is
# not changed.
set -euo pipefail
[ $# -ge 3 ] || {
  echo "usage: new-worktree.sh WORKDIR NAME BRANCH [BASE]" >&2; exit 2
}
work=$1 name=$2 branch=$3
# The main worktree: submodules borrow objects from it, and borrowing from another worktree would
# break them when that one is removed.
repo=$(git worktree list --porcelain | head -1)
repo=${repo#worktree }
git -C "$repo" fetch -q origin
base=${4:-$(git -C "$repo" symbolic-ref --short refs/remotes/origin/HEAD)}
wt=$work/wt-$name
mkdir -p "$work/tasks" "$work/reports" "$work/drafts" "$work/scratch-$name"
git -C "$repo" worktree add -q --no-track -b "$branch" "$wt" "$base"

# Initializes in $2 each submodule that is initialized in $1, at any depth.
init_submodules() {
  local from=$1 to=$2 path
  [ -f "$to/.gitmodules" ] || return 0
  # With -z an entry is its key, a newline and its value; both may contain spaces.
  while IFS= read -r -d '' path; do
    path=${path#*$'\n'}
    [ -e "$from/$path/.git" ] || continue
    git -C "$to" submodule update -q --init --reference "$from/$path" -- "$path" </dev/null
    init_submodules "$from/$path" "$to/$path"
  done < <(git config -z -f "$to/.gitmodules" --get-regexp '^submodule\..*\.path$')
}
init_submodules "$repo" "$wt"
echo "$wt is on $branch, cut from $base ($(git -C "$wt" rev-parse --short HEAD))"
