#!/bin/sh
# Local, pinned toolchain. No changes to the user's global search path.
set -eu
cd "$(dirname "$0")/.."
root="$PWD/.tools"
mkdir -p "$root"
fetch_checked() {
    curl -fLsS --retry 3 "$1" -o "$root/$file"
    if command -v sha256sum >/dev/null; then
        echo "$sha  $root/$file" | sha256sum -c -
    else
        echo "$sha  $root/$file" | shasum -a 256 -c -
    fi
}

platform=$(uname -sm)
if [ "${1-}" = leanox ]; then
    case "$platform" in
      "Darwin arm64") host=macos-arm64; sha=d1836f3bacce30daaa7909cf09e8e2b3e13827b3b1251e7dd02df031911d1e84 ;;
      "Linux x86_64") host=linux-x86_64; sha=8e412a5bcbbe4e5b59109695844c55af8cd974f637fa0acb1f4bc86817faf6a5 ;;
      "Linux aarch64") host=linux-aarch64; sha=7ac0fca3e525d13d8c0cd7cfdbfc21b2375e5e7b2798ce6f9c9ac84d3b07ae0f ;;
      *) echo "Set BLEAN_LEANOX to the LeanOx executable on this host" >&2; exit 1 ;;
    esac
    file="leanox-0.3.3-$host.tar.gz"
    fetch_checked "https://github.com/querygraph/leanox/releases/download/v0.3.3/$file"
    tar xzf "$root/$file" -C "$root"
    ln -sf "leanox-0.3.3-$host/bin/leanox" "$root/leanox"
    exit 0
fi

case "$platform" in
  "Darwin arm64") host=macos-arm64; sha=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355 ;;
  "Linux x86_64") host=linux-x86_64; sha=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a ;;
  "Linux aarch64") host=linux-arm64; sha=d91624e00ac7560d213b17b6e0e44bd147710971a15a4fbd6985bf6efb506d7e ;;
  *) echo "No Blood 0.0.23 archive configured for this host" >&2; exit 1 ;;
esac
if [ ! -x "$root/blood" ]; then
    file="blood-0.0.23-$host.tar.gz"
    fetch_checked "https://github.com/anomalyco/blood/releases/download/v0.0.23/$file"
    tar xzf "$root/$file" -C "$root"
fi
"$root/blood" --version
# The compiler alone, to build BLean without the other checkers.
if [ "${1-}" = blood ]; then exit 0; fi
cargo install --locked --root "$root" --version '=0.4.2' gruszka
cargo install --locked --root "$root" --version '=0.8.1' susz
