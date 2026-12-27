#!/bin/sh
# Set LEAN_BIN to the bin folder of a Lean distribution to pin the whole run.
set -eu
lab=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH='' cd -- "$lab/../.." && pwd)
cd "$root"
out=${1:-"$root/build/ferry"}
mkdir -p "$out"
out=$(CDPATH='' cd -- "$out" && pwd)
bin=${LEAN_BIN:-"$(lean --print-prefix)/bin"}
bin=$(CDPATH='' cd -- "$bin" && pwd -P)
export LEAN_SYSROOT=$(dirname "$bin")
export PATH="$bin:$PATH"
export LEAN_PATH="$out"
blean=${BLEAN:-"$root/blean"}
case "$blean" in /*) ;; *) blean="$root/$blean" ;; esac
python3 "$lab/capture.py" begin lean "$out" "$bin"
"$bin/lean" --version >"$out/lean.version"
cat "$out/lean.version"
cd "$lab"
"$bin/lean" -o "$out/Ferry.olean" Ferry.lean
"$bin/lean" --run Ferry.lean >"$out/lean.rows"
LEAN_PATH="$out" "$bin/leanexport" Ferry -- Ferry.receipt >"$out/Ferry.ndjson"
"$bin/leanchecker" --from-export "$out/Ferry.ndjson"
"$blean" native -j 2 "$out/Ferry.ndjson"
BLEAN_REFERENCE=1 "$blean" native -j 1 "$out/Ferry.ndjson"
wc -l "$out/lean.rows"
python3 "$lab/capture.py" finish lean "$out" "$bin"
