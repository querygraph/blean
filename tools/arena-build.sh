#!/bin/sh
# Build the export checker for the Lean Kernel Arena, leaving ./blean. Needs
# curl, Python and Clang 16 or later with lld. The Arena's environment has no
# Clang, so there it comes from the same nixpkgs as everything else, for this
# build alone. The pinned Blood compiler goes under .tools.
set -eu
cd "$(dirname "$0")/.."
nixpkgs=github:NixOS/nixpkgs/ff8c1669a92f2e940794464130164ea73ed8c9a6
# The machine may have an older Clang of its own, which will not do.
major=$(clang -dumpversion 2>/dev/null | cut -d. -f1)
if [ "${major:-0}" -lt 16 ] && [ -z "${BLEAN_IN_NIX-}" ] && command -v nix >/dev/null; then
    BLEAN_IN_NIX=1 exec nix --extra-experimental-features "nix-command flakes" \
        shell "$nixpkgs#clang" "$nixpkgs#lld" "$nixpkgs#llvm" -c sh tools/arena-build.sh
fi
clang=$(command -v clang)
# Blood has Clang keep a frame pointer in every function, which only profilers
# need. Leaving it out saves 1.5% of the instructions. The setting stands in the
# code that Blood hands over, so a Clang of our own takes it out first.
mkdir -p build/cc
cat > build/cc/clang <<EOF
#!/bin/sh
# Written by tools/arena-build.sh.
if [ "\$1" = --version ]; then "$clang" --version && echo "without frame pointers"; exit; fi
for a in "\$@"; do
    case "\$a" in *.ll)
        sed 's/"frame-pointer"="[a-z-]*"/"frame-pointer"="none"/' "\$a" > "\$a.new" && mv "\$a.new" "\$a" ;;
    esac
done
exec "$clang" "\$@"
EOF
chmod +x build/cc/clang
BLOOD_CC=$PWD/build/cc/clang
export BLOOD_CC
sh tools/bootstrap.sh blood
PATH="$PWD/.tools:$PATH"
export PATH
# Thin link-time optimization lets the compiler inline across the kernel's
# files. With the profile it saves about a twentieth of the instructions.
sh tools/blood.sh build --release --lto=thin -o "$PWD/blean"

# Tune the build with a profile of a short export, about a tenth faster. The
# plain build stays if the tool that reads profiles is missing or does not fit.
tune() {
    rm -rf build/tune && mkdir -p build/tune || return 1
    python3 -c 'import lzma, sys; sys.stdout.buffer.write(lzma.open(sys.argv[1]).read())' \
        tests/train/init-start.ndjson.xz > build/tune/train.ndjson || return 1
    sh tools/blood.sh build --release --lto=thin --pgo "generate=$PWD/build/tune/raw" -o "$PWD/build/tune/train" || return 1
    # One worker, so that it gets past its first session. See `OPEN` in value.blood.
    build/tune/train native -j 1 build/tune/train.ndjson || return 1
    $1 merge -o build/tune/profile build/tune/raw/*.profraw || return 1
    sh tools/blood.sh build --release --lto=thin --pgo "use=$PWD/build/tune/profile" -o "$PWD/build/tune/blean" || return 1
    mv build/tune/blean ./blean
}
if command -v llvm-profdata >/dev/null; then profdata=llvm-profdata
elif command -v xcrun >/dev/null; then profdata="xcrun llvm-profdata"
else profdata=; fi
if [ -n "$profdata" ] && tune "$profdata"; then echo "tuned build"; else echo "plain build"; fi
python3 tests/test_native.py
