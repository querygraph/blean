#!/bin/sh
# Opt in to keeping allocation space between batches during a large replay.
# Preserve caller choices, even an explicitly empty GLIBC_TUNABLES.
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
if [ "${GLIBC_TUNABLES+x}" != x ] && [ "$(uname -s)" = Linux ]; then
    export GLIBC_TUNABLES=glibc.malloc.hugetlb=1:glibc.malloc.top_pad=67108864:glibc.malloc.mmap_threshold=33554432:glibc.malloc.trim_threshold=134217728
fi
exec "$root/blean" native "$@"
