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

version=0.0.25
case "$platform" in
  "Darwin arm64") host=macos-arm64; sha=d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566 ;;
  "Linux x86_64") host=linux-x86_64; sha=0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84 ;;
  "Linux aarch64") host=linux-arm64; sha=68a0dd09f4386ee8a39c4120857e015fc94afa1830ca98341bb7a0fb294b2249 ;;
  *) echo "No Blood $version archive configured for this host" >&2; exit 1 ;;
esac
# Keep each compiler with its matching standard library. An existing .tools
# may have a different version at its root from an earlier bootstrap.
dist="blood-$version-$host"
installed() {
    [ -x "$1/blood" ] && [ -x "$1/blood-dev" ] && [ -d "$1/std-store" ] || return 1
    case "$("$1/blood" --version 2>/dev/null)" in
        "blood $version "*) return 0 ;;
        *) return 1 ;;
    esac
}
if ! installed "$root/$dist"; then
    file="$dist.tar.gz"
    fetch_checked "https://github.com/anomalyco/blood/releases/download/v$version/$file"
    stage=$(mktemp -d "$root/.blood.XXXXXX")
    trap 'rm -rf "$stage"' EXIT
    tar xzf "$root/$file" -C "$stage"
    installed "$stage" || { echo "Bad Blood $version installation" >&2; exit 1; }
    if [ -e "$root/$dist" ] || [ -L "$root/$dist" ]; then
        # Preserve a partial installation without nesting a fresh one in it.
        old=$(mktemp -d "$root/.old-blood.XXXXXX")
        mv "$root/$dist" "$old/"
    fi
    mv "$stage" "$root/$dist"
    trap - EXIT
fi
ln -sfn "$dist/blood" "$root/blood"
ln -sfn "$dist/blood-dev" "$root/blood-dev"
"$root/blood" --version
# The compiler alone, to build BLean without the other checkers.
if [ "${1-}" = blood ]; then exit 0; fi
cargo install --locked --root "$root" --version '=0.4.2' gruszka
cargo install --locked --root "$root" --version '=0.8.1' susz
