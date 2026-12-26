#!/bin/sh
# Build the export checker for the Lean Kernel Arena, leaving ./blean. Needs
# curl and a C compiler. The pinned Blood compiler goes under .tools.
set -eu
cd "$(dirname "$0")/.."
sh tools/bootstrap.sh blood
PATH="$PWD/.tools:$PATH"
export PATH
blood build --release -o ./blean
python3 tests/test_native.py
