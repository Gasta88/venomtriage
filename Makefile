.PHONY: ci test lint determinism

ci: test lint determinism

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests

# issue-7 AC-5/FR-7: two CLI runs into throwaway dirs must be
# byte-identical (`diff -r` empty). Stdlib-only gate (DEC-b): this
# target shells only to the CLI and diff; .github/workflows/ci.yml is
# untouched — it already invokes `make ci`.
determinism:
	rm -rf .ci-out-a .ci-out-b
	PYTHONPATH=src python -m venomtriage.cli run --offline --panel data/fixtures/panel.tsv --out .ci-out-a
	PYTHONPATH=src python -m venomtriage.cli run --offline --panel data/fixtures/panel.tsv --out .ci-out-b
	diff -r .ci-out-a .ci-out-b
	rm -rf .ci-out-a .ci-out-b
