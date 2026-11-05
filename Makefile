.PHONY: help setup test-offline check-install quick gate-1 gate-2 gate-3 gate-4 gate-5-dry-run rag-rebuild rag-benchmark status

UV := uv run --locked --extra build --extra rag
PYTHON ?= .venv/bin/python

help:
	@echo 'make setup          Install pinned Python dependencies'
	@echo 'make test-offline   Run CI checks using existing Python (override PYTHON as needed)'
	@echo 'make check-install  Verify an installed FlipperDev wheel outside this checkout'
	@echo 'make quick          Run lightweight parser/filter checks without firmware builds'
	@echo 'make gate-1         Rebuild corpus, smoke-build an app, run foundation tests'
	@echo 'make rag-rebuild    Rebuild corpus, chunks, and lexical index in order'
	@echo 'make rag-benchmark  Rerun the retrieval benchmark on the current index'
	@echo 'make gate-2         Rebuild RAG artifacts, rerun benchmark, run RAG tests'
	@echo 'make gate-3         Run harness tests and demo builds'
	@echo 'make gate-4         Verify held-out M4 task feasibility and run M4 evaluation tests'
	@echo 'make gate-5-dry-run Run M5 synthetic-data dry-run pipeline and verification tests'
	@echo 'make status         Show current working-tree changes'

setup:
	uv sync --locked --python 3.12 --extra build --extra rag

# Integration modules below need generated corpus/RAG artifacts, pinned firmware,
# or the SDK. Keep this target usable in a checkout with only .[test] installed.
test-offline:
	"$(PYTHON)" -m pytest -q \
		--ignore=tests/test_bloat_filter.py \
		--ignore=tests/test_dataset_pipeline.py \
		--ignore=tests/test_evaluation_milestone4.py \
		--ignore=tests/test_fam_parser.py \
		--ignore=tests/test_harness_milestone3.py \
		--ignore=tests/test_luna_batch_queue.py \
		--ignore=tests/test_pilot_dry_run_milestone5.py \
		--ignore=tests/test_rag_milestone2.py

check-install:
	"$(PYTHON)" tools/check_dev_install.py

quick:
	$(UV) pytest -q -m 'not corpus and not ufbt' tests/test_fam_parser.py tests/test_bloat_filter.py

gate-1:
	$(UV) flipperdev-audit
	$(UV) flipperdev-ufbt-smoke
	$(UV) pytest -q tests/test_bloat_filter.py tests/test_fam_parser.py

rag-rebuild:
	$(UV) flipperdev-audit
	$(UV) flipperdev-chunk
	$(UV) flipperdev-lexical-index

rag-benchmark:
	# Dense cache validity is under repair; rebuild generated vectors for a trustworthy gate.
	rm -f data/rag/dense_*.npz
	$(UV) flipperdev-hybrid-eval

gate-2: rag-rebuild rag-benchmark
	$(UV) pytest -q tests/test_rag_milestone2.py

gate-3:
	$(UV) pytest -q tests/test_harness_milestone3.py

gate-4:
	$(UV) pytest -q tests/test_evaluation_milestone4.py

gate-5-dry-run:
	$(UV) python -m flipperdev.data_pipeline.pilot_dry_run
	$(UV) pytest -q tests/test_pilot_dry_run_milestone5.py

status:
	git status --short
