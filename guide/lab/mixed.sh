#!/bin/sh
# A single theorem with two very different workloads. Lean 4.38.0-rc1.
set -eu
lab=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH='' cd -- "$lab/../.." && pwd)
cd "$root"
out=${1:-"$root/build/mixed"}
mkdir -p "$out"
out=$(CDPATH='' cd -- "$out" && pwd)
bin=${LEAN_BIN:-"$(lean --print-prefix)/bin"}
bin=$(CDPATH='' cd -- "$bin" && pwd -P)
export LEAN_SYSROOT=$(dirname "$bin")
export PATH="$bin:$PATH"
export LEAN_PATH="$out"
blean=${BLEAN:-"$root/blean"}
case "$blean" in /*) ;; *) blean="$root/$blean" ;; esac
"$bin/lean" --version
cd "$lab"
"$bin/lean" -s 131072 -o "$out/Mixed.olean" Mixed.lean
LEAN_PATH="$out" "$bin/leanexport" Mixed -- mixedBudget >"$out/mixed.ndjson"
"$bin/leanchecker" --from-export "$out/mixed.ndjson"
BLEAN_NOTES=1 "$blean" native -j 1 "$out/mixed.ndjson"
