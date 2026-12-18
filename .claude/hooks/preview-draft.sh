#!/usr/bin/env bash
# PostToolUse(Edit|Write): show an approval draft written under <scratchpad>/drafts/ to the user.
# Inside cmux: one markdown viewer pane per session, one tab per draft; the viewer live-reloads,
# so a draft that already has a tab needs nothing. Inside Rex: a markless pane beside this
# session's own pane. Otherwise: Arto, with drafts/ in the sidebar.
# When neither can show it, tell the model so it presents the body in chat instead.
IN=$(cat)
if command -v jq >/dev/null; then
  FILE=$(jq -r '.tool_input.file_path // empty' <<<"$IN")
elif [[ $IN =~ \"file_path\"[[:space:]]*:[[:space:]]*\"([^\"]*)\" ]]; then
  FILE=${BASH_REMATCH[1]}
fi
case "$FILE" in
  /private/tmp/claude-*/scratchpad/drafts/*.md | /tmp/claude-*/scratchpad/drafts/*.md) ;;
  *) exit 0 ;;
esac
DRAFTS="${FILE%%/scratchpad/drafts/*}/scratchpad/drafts"

# printf, not jq: this must still work where jq is missing. The path matched the case
# pattern above, so only " and \ need escaping.
not_shown() {
  local f=${FILE//\\/\\\\}
  f=${f//\"/\\\"}
  printf '{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"preview-draft: no viewer could display %s. The user has NOT seen this draft; present its full body in chat."}}\n' "$f"
  exit 0
}

CMUX=/Applications/cmux.app/Contents/Resources/bin/cmux
if [ -n "$CMUX_WORKSPACE_ID" ] && [ -x "$CMUX" ] && "$CMUX" ping >/dev/null 2>&1; then
  # path<TAB>surface ref of the tab opened for it; scratchpad is per session, so this is too
  STATE="$DRAFTS/.cmux-viewer.tsv"
  PANELS=$("$CMUX" --json list-panels 2>/dev/null)
  live() { jq -r --arg r "$1" '.surfaces[] | select(.ref == $r and .type == "markdown") | .pane_ref' <<<"$PANELS"; }

  pane=""
  if [ -f "$STATE" ]; then
    known=$(awk -F'\t' -v p="$FILE" '$1 == p { s = $2 } END { print s }' "$STATE")
    [ -n "$known" ] && [ -n "$(live "$known")" ] && exit 0
    # pane of any tab this session opened that is still alive
    while IFS=$'\t' read -r _ ref; do
      p=$(live "$ref")
      [ -n "$p" ] && pane=$p
    done <"$STATE"
  fi

  out=$("$CMUX" markdown open "$FILE" --focus false 2>/dev/null) || not_shown
  [[ $out =~ surface=(surface:[0-9]+) ]] || not_shown
  surface=${BASH_REMATCH[1]}
  [ -n "$pane" ] && "$CMUX" move-surface --surface "$surface" --pane "$pane" --focus false >/dev/null 2>&1
  printf '%s\t%s\n' "$FILE" "$surface" >>"$STATE"
  exit 0
fi

# Rex: anchor on REX_BLOCK, the pane this Claude runs in, so the viewer lands beside it and not
# beside whichever pane has focus. One viewer per draft, stacked in a single column: the first
# opens to the right, each later one below the newest viewer still open, so the column is
# followed even if the user moved it.
# markless --watch re-renders on every write, so a draft already on screen needs nothing.
# No --no-inline-math: markless can only place a Typst-rendered inline formula on a line of its
# own, which breaks the sentence; a Unicode approximation keeps it in the text. $$ blocks are
# still rendered by Typst.
if [ -n "$REX_BLOCK" ] && command -v rex >/dev/null && MARKLESS=$(command -v markless); then
  STATE="$DRAFTS/.rex-viewer" # path<TAB>block showing it, oldest first
  viewers=()                  # blocks still on screen, top to bottom
  if [ -f "$STATE" ]; then
    while IFS=$'\t' read -r shown block; do
      info=$(rex block inspect "$block" --json 2>/dev/null </dev/null) || continue
      [[ $info =~ \"placement\":\ *\"placed\" ]] || continue
      [ "$shown" = "$FILE" ] && exit 0
      viewers+=("$block")
    done <"$STATE"
  fi
  if [ ${#viewers[@]} -eq 0 ]; then
    place=(-b "$REX_BLOCK" --split=right)
  else
    place=(-b "${viewers[${#viewers[@]} - 1]}" --split=below)
  fi
  out=$(rex split "${place[@]}" --focus=false --label draft \
    --shell=none --json -- "$MARKLESS" --watch "$FILE" 2>/dev/null) || not_shown
  [[ $out =~ \"block_ids\"[^]]*\"(block:[^\"]+)\" ]] || not_shown
  viewers+=("${BASH_REMATCH[1]}")
  printf '%s\t%s\n' "$FILE" "${BASH_REMATCH[1]}" >>"$STATE"

  # Splitting the bottom viewer each time nests the splits: each border divides one viewer from
  # all those below it. Equal heights therefore need 1/n, 1/(n-1), ..., 1/2 from the top down.
  # A border that no longer exists because the user moved a viewer just fails.
  n=${#viewers[@]}
  for ((i = 0; i < n - 1; i++)); do
    args=$(awk -v k=$((n - i)) -v b="${viewers[i]}" -v a="${viewers[i + 1]}" 'BEGIN {
      printf "{\"direction\":\"vertical\",\"ratio\":%.4f,\"before_block_id\":\"%s\",\"after_block_id\":\"%s\"}", 1 / k, b, a
    }')
    rex api call -s "$REX_BLOCK" session.resize_pane "$args" >/dev/null 2>&1
  done
  exit 0
fi

# Arto re-renders a file that changes on disk, but opens it again each time it is handed over,
# so hand each draft over once per Arto run, in a window of its own. The pid scopes the record
# to that run.
STATE="$DRAFTS/.arto-opened"
arto_pid() { pgrep -x arto 2>/dev/null | head -n 1; }
pid=$(arto_pid)
if [ -n "$pid" ]; then
  grep -qxF "$pid"$'\t'"$FILE" "$STATE" 2>/dev/null && exit 0
  arto --open=new --behind --directory="$DRAFTS" "$FILE" >/dev/null 2>&1 || not_shown
elif [ -d /Applications/Arto.app ]; then
  open -g -a Arto "$FILE" 2>/dev/null || not_shown
  # record under the pid of the run just launched, or the next edit opens the draft again
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    pid=$(arto_pid)
    [ -n "$pid" ] && break
    sleep 0.2
  done
  [ -n "$pid" ] || exit 0
else
  not_shown
fi
printf '%s\t%s\n' "$pid" "$FILE" >>"$STATE"
exit 0
