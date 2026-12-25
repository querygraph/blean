#!/bin/sh
# Local, pinned toolchain. No changes to the user's global search path.
set -eu
cd "$(dirname "$0")/.."
root="$PWD/.tools"
mkdir -p "$root"
case "$(uname -sm)" in
  "Darwin arm64") host=macos-arm64; sha=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355 ;;
  "Linux x86_64") host=linux-x86_64; sha=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a ;;
  "Linux aarch64") host=linux-arm64; sha=d91624e00ac7560d213b17b6e0e44bd147710971a15a4fbd6985bf6efb506d7e ;;
  *) echo "No Blood 0.0.23 archive configured for this host" >&2; exit 1 ;;
esac
if [ ! -x "$root/blood" ]; then
    file="blood-0.0.23-$host.tar.gz"
    curl -fLsS --retry 3 "https://github.com/anomalyco/blood/releases/download/v0.0.23/$file" -o "$root/$file"
    if command -v sha256sum >/dev/null; then
        echo "$sha  $root/$file" | sha256sum -c -
    else
        echo "$sha  $root/$file" | shasum -a 256 -c -
    fi
    tar xzf "$root/$file" -C "$root"
fi
"$root/blood" --version
cargo install --locked --root "$root" --version '=0.4.2' gruszka
cargo install --locked --root "$root" --version '=0.8.1' susz
