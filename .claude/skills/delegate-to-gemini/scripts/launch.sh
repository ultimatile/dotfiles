#!/usr/bin/env bash
# usage: launch.sh WORKDIR NAME...
# Starts agy for each NAME in its own Rex pane, in WORKDIR/wt-NAME, on the task
# WORKDIR/tasks/NAME.md, and adds "NAME BLOCK_ID" to WORKDIR/blocks.txt. Panes go into one window;
# a later call adds to it. WORKDIR/allow.txt, if there is one, lists command prefixes, one per
# line, that agy may run without asking, besides those in agy-settings.json.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 2 ] || {
  echo "usage: launch.sh WORKDIR NAME..." >&2; exit 2
}
work=$(cd "$1" && pwd)
shift
for name; do
  [ -d "$work/wt-$name" ] || {
    echo "no worktree $work/wt-$name" >&2; exit 1
  }
  [ -s "$work/tasks/$name.md" ] || {
    echo "no task $work/tasks/$name.md" >&2; exit 1
  }
  if grep -nE '@[A-Z_]+@' "$work/tasks/$name.md"; then
    echo "unfilled placeholders in $work/tasks/$name.md" >&2
    exit 1
  fi
done

settings=$work/agy-settings.json
touch "$work/allow.txt" "$work/blocks.txt"
jq --rawfile extra "$work/allow.txt" \
  '.permissions.allow += ($extra | split("\n") | map(select(length > 0) | "command(\(.))"))' \
  "$here/../agy-settings.json" >"$settings"

screen() { rex capture -b "$1" --trim 2>/dev/null; }
anchor=
while read -r _ block; do
  if screen "$block" >/dev/null; then
    anchor=$block; break
  fi
done <"$work/blocks.txt"

started=()
for name; do
  run=("$here/run-agy.sh" "$settings" "$work/tasks/$name.md")
  if [ -z "$anchor" ]; then
    out=$(rex window new gemini --focus=false --json -c "$work/wt-$name" -- "${run[@]}")
  else
    out=$(rex split -b "$anchor" --focus=false --label "$name" --json -c "$work/wt-$name" -- "${run[@]}")
  fi
  # A split also reports its anchor, so take the new block by its key.
  block=$(jq -er '.block_ids[0]' <<<"$out")
  anchor=${anchor:-$block}
  echo "$name $block" >>"$work/blocks.txt"
  started+=("$name $block")
done

# agy asks once per folder whether to trust it. Say yes only when the folder it names is the
# worktree it was started in; the path can be wrapped over several lines.
for entry in "${started[@]}"; do
  name=${entry%% *} block=${entry#* } state="did not start"
  for _ in $(seq 60); do
    text=$(screen "$block") || {
      state="exited"; break
    }
    if grep -q 'I trust this folder' <<<"$text"; then
      if tr -d ' \n' <<<"$text" | grep -qF "$work/wt-$name"; then
        rex send-key -b "$block" ctrl+enter
        state="started"
      else
        state="asks to trust another folder: look at the pane"
      fi
      break
    fi
    if grep -q 'esc to cancel' <<<"$text"; then
      state="started"; break
    fi
    sleep 1
  done
  echo "$name $block: $state"
done
