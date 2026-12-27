#!/bin/sh
# Install the two real 0.1.0 releases into separate, disposable clients.
set -eu
lab=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH='' cd -- "$lab/../.." && pwd)
out=${2:-"$root/build/ferry"}
mkdir -p "$out"
out=$(CDPATH='' cd -- "$out" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
case "$1" in
  blood)
    python3 "$lab/capture.py" begin blood "$out"
    blood --version >"$out/blood.version"
    cat "$out/blood.version"
    blood new pier
    cd pier
    hash=blake3:bcbadd8d82e0eb64a6e86010e224519fb939b73a569171ad202f13d1c7a107f8
    blood pkg add https://den.blood.fast/brattle_ferry.git \
        --name brattle_ferry --tag v0.1.0 --hash "$hash"
    cp "$lab/ferry-client.blood.txt" main.blood
    blood build -o ./pier
    ./pier >"$out/blood.rows.tmp"
    mv "$out/blood.rows.tmp" "$out/blood.rows"
    cp package.blood "$out/client.blood.txt"
    ;;
  rattle)
    python3 "$lab/capture.py" begin rattle "$out"
    rat --version >"$out/rat.version"
    cat "$out/rat.version"
    rat new pier --bin
    cd pier
    rat add brattle_ferry@=0.1.0
    cp "$lab/ferry-client.rt" src/main.rt
    rat lock --check
    rat audit
    grep -q ef22769b7fdeea48845e017fa55b5360ec19537cbfd72c554993c0818ea4dd68 rat.lock
    cp rat.lock "$out/client.rat.lock"
    rat run --locked >"$out/rattle.rows.tmp"
    mv "$out/rattle.rows.tmp" "$out/rattle.rows"
    ;;
  *) echo "usage: $0 blood|rattle [out]" >&2; exit 2;;
esac
wc -l "$out/$1.rows"
python3 "$lab/capture.py" finish "$1" "$out"
