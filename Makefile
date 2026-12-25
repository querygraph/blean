export PATH := $(CURDIR)/.tools:$(CURDIR)/.tools/bin:$(PATH)
JOBS ?= 8

.PHONY: all bootstrap test arena arena-gruszka oracle
all: blean

bootstrap:
	sh tools/bootstrap.sh

blean: $(wildcard *.blood)
	blood build -o ./blean

test: blean
	blood test
	python3 tests/test_cli.py

oracle: blean
	python3 tools/oracle.py

arena: blean
	if [ -z "$$BLEAN_LEANOX" ] && [ ! -x .tools/leanox ]; then sh tools/bootstrap.sh leanox; fi
	BLEAN_LEANOX="$${BLEAN_LEANOX:-$(CURDIR)/.tools/leanox}" python3 tools/arena.py --jobs 1 $(JOBS)

arena-gruszka: blean
	env -u BLEAN_LEANOX python3 tools/arena.py --jobs 1 $(JOBS)
