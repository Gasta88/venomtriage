.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests
