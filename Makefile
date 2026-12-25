export PATH := $(CURDIR)/.tools:$(CURDIR)/.tools/bin:$(PATH)
JOBS ?= 8

.PHONY: all bootstrap test arena
all: blean

bootstrap:
	sh tools/bootstrap.sh

blean: $(wildcard *.blood)
	blood build -o ./blean

test: blean
	blood test

arena: blean
	python3 tools/arena.py --jobs 1 $(JOBS)
