#!/usr/bin/env bash
# usage: watch.sh WORKDIR   (run it with the Monitor tool)
# Prints a line when a pane in WORKDIR/blocks.txt is done (WORKDIR/reports/NAME.done exists), shows
# a new permission prompt, sits idle for a minute without being done, or has exited. Ends when none
# is left. blocks.txt is read again each round, so panes can be added while it runs.
set -u
work=$1
declare -A state idle over
while :; do
  left=0
  while read -r name block; do
    [ -n "${over[$block]:-}" ] && continue
    if [ -e "$work/reports/$name.done" ]; then
      echo "$name: done"
      over[$block]=1; continue
    fi
    if ! text=$(rex capture -b "$block" --trim 2>/dev/null); then
      echo "$name: exited"
      over[$block]=1; continue
    fi
    left=$((left + 1))
    text=$(tail -40 <<<"$text")
    if grep -qE 'Requesting permission|Run this command\?|trust this folder' <<<"$text"; then
      # The checksum of the request tells a new prompt from the one already reported.
      now="needs permission ($(awk '/Run this command/{f=0} f; /Requesting permission/{f=1}' <<<"$text" | cksum | cut -d' ' -f1))"
      idle[$block]=0
    elif grep -qE 'esc to cancel|[0-9]+ task\(s\)' <<<"$text"; then
      now=running
      idle[$block]=0
    else
      idle[$block]=$((${idle[$block]:-0} + 1))
      now=${state[$block]:-running}
      [ "${idle[$block]}" -ge 12 ] && now="idle without being done"
    fi
    if [ "$now" != "${state[$block]:-}" ]; then
      [ "$now" = running ] || echo "$name: $now"
      state[$block]=$now
    fi
  done <"$work/blocks.txt"
  [ "$left" = 0 ] && exit 0
  sleep 5
done
