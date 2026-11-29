.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m py_compile src/venomtriage/__init__.py
