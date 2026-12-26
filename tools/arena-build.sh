#!/bin/sh
# Build the export checker for the Lean Kernel Arena, leaving ./blean. Needs
# curl, Python and Clang 16 or later with lld. The Arena's environment has no
# Clang, so there it comes from the same nixpkgs as everything else, for this
# build alone. The pinned Blood compiler goes under .tools.
set -eu
cd "$(dirname "$0")/.."
nixpkgs=github:NixOS/nixpkgs/ff8c1669a92f2e940794464130164ea73ed8c9a6
if ! command -v clang >/dev/null && [ -z "${BLEAN_IN_NIX-}" ] && command -v nix >/dev/null; then
    BLEAN_IN_NIX=1 exec nix --extra-experimental-features "nix-command flakes" \
        shell "$nixpkgs#clang" "$nixpkgs#lld" -c sh tools/arena-build.sh
fi
sh tools/bootstrap.sh blood
PATH="$PWD/.tools:$PATH"
export PATH
blood build --release -o ./blean
python3 tests/test_native.py
