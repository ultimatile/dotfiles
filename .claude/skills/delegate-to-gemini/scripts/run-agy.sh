#!/bin/sh
# usage: run-agy.sh SETTINGS TASK   (launch.sh starts it in the worktree)
exec agy --mode accept-edits --settings "$1" -i "$(cat "$2")"
