#!/bin/sh
# Blood loads a package only if it contains no symbolic links. The book
# publisher puts a versioned link under blog/dist, so give Blood just the
# BLean package. Callers pass absolute output and profile paths.
set -eu
cd "$(dirname "$0")/.."
PATH="$PWD/.tools:$PATH"
export PATH
mkdir -p build
src=$(mktemp -d "$PWD/build/source.XXXXXX")
trap 'rm -rf "$src"' EXIT
mkdir "$src/kernel"
# Preserve any symlink in the source itself for Blood's own check.
cp -RP ./*.blood "$src/"
cp -RP kernel/*.blood "$src/kernel/"
(cd "$src" && blood "$@")
