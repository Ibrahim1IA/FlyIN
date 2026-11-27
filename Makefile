PYTHON      ?= python3
MAP         ?= maps/easy/01_linear_path.txt
ARGS        ?=
MAIN        := fly_in.py
MYPY_FLAGS  := --warn-return-any --warn-unused-ignores --ignore-missing-imports \
               --disallow-untyped-defs --check-untyped-defs

.PHONY: all install run visual debug clean lint lint-strict test benchmark

all: run

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) $(MAIN) $(MAP) $(ARGS)

visual:
	$(PYTHON) $(MAIN) $(MAP) --visual $(ARGS)

debug:
	$(PYTHON) -m pdb $(MAIN) $(MAP) $(ARGS)

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache

lint:
	flake8 .
	mypy . $(MYPY_FLAGS)

lint-strict:
	flake8 .
	mypy . --strict

test:
	$(PYTHON) -m pytest -q

benchmark:
	@for map in maps/easy/*.txt maps/medium/*.txt maps/hard/*.txt; do \
		printf "%-42s " "$$map"; \
		$(PYTHON) $(MAIN) "$$map" --no-color --check 2>&1 >/dev/null; \
	done
