#!/bin/sh
set -eu

source=$(dirname "$0")/config.toml
target_dir=$HOME/.codex
target=$target_dir/config.toml

umask 077
mkdir -p "$target_dir"
touch "$target"

exec yq eval-all -p toml -o toml -i ". as \$file ireduce ({}; . * \$file)" \
  "$target" "$source"
