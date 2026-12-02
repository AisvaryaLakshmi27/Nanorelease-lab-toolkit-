.PHONY: install test demo serve benchmark clean
install:
	pip install -e .
test:
	python -m unittest discover -s tests -v
demo:
	python -m nanorelease demo
serve:
	python -m nanorelease serve --port 8765
benchmark:
	python benchmarks/ci_coverage.py
clean:
	rm -rf build dist *.egg-info src/*.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
