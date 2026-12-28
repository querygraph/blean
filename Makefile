export PATH := $(CURDIR)/.tools:$(CURDIR)/.tools/bin:$(PATH)
JOBS ?= 8

.PHONY: all bootstrap test arena arena-gruszka oracle oracle-next pgo fuzz corpus
all: blean

bootstrap:
	sh tools/bootstrap.sh

blean: tools/blood.sh $(wildcard *.blood kernel/*.blood .tools/blood)
	sh tools/blood.sh build -o "$(CURDIR)/blean"

test: blean
	sh tools/blood.sh test
	python3 tests/test_cli.py
	python3 tests/test_native.py
	python3 tests/test_nested.py
	python3 tests/test_copies.py
	python3 tests/test_sets.py
	python3 tests/test_binders.py
	python3 tests/test_blocks.py
	python3 tests/test_local_bindings.py
	python3 tests/test_repeats.py
	python3 tests/test_stuck.py
	python3 tests/test_domains.py
	python3 tests/test_arguments.py
	python3 tests/test_proofs.py
	python3 tests/test_names.py

oracle: blean
	python3 tools/oracle.py

# The same with the release whose exports have format 3.2.
oracle-next: blean
	ELAN_TOOLCHAIN=leanprover/lean4:v4.38.0-rc1 python3 tools/oracle.py

arena: blean
	if [ -z "$$BLEAN_LEANOX" ] && [ ! -x .tools/leanox ]; then sh tools/bootstrap.sh leanox; fi
	BLEAN_LEANOX="$${BLEAN_LEANOX:-$(CURDIR)/.tools/leanox}" python3 tools/arena.py --jobs 1 $(JOBS)

arena-gruszka: blean
	env -u BLEAN_LEANOX python3 tools/arena.py --jobs 1 $(JOBS)

# A build tuned by a profile of the kernel on one large export. The profile
# tool must match Blood's compiler, which on macOS is Apple's.
PGO_TRAIN ?= build/Init.ndjson
PROFDATA ?= $(if $(filter Darwin,$(shell uname -s)),xcrun llvm-profdata,llvm-profdata)

pgo:
	rm -rf build/pgo && mkdir -p build/pgo
	sh tools/blood.sh build --release --lto=thin --pgo "generate=$(CURDIR)/build/pgo/raw" -o "$(CURDIR)/build/pgo/blean-train"
	build/pgo/blean-train native -j 8 "$(PGO_TRAIN)"
	$(PROFDATA) merge -o build/pgo/blean.profdata build/pgo/raw/*.profraw
	sh tools/blood.sh build --release --lto=thin --pgo "use=$(CURDIR)/build/pgo/blean.profdata" -o "$(CURDIR)/blean"

# The Arena's small cases as files, checked against its hashes.
corpus: build/current/good
build/current/good:
	python3 tools/measure.py --extract build/current

# Do the two kernels agree, and does another layout change a verdict?
fuzz: blean build/current/good
	python3 tools/fuzz.py --binary ./blean $(FUZZ_FLAGS) build/current/good
