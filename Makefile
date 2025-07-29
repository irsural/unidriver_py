root := $(shell dirname $(realpath $(firstword $(MAKEFILE_LIST))))

export PYTHONPATH=$(root)

PYTHON := python3
num_of_proc := $(shell nproc)
src_dirname=unidriver_py
src_dir := $(root)/$(src_dirname)

docs_root := $(root)/docs
docs_build_folder := $(root)/build/docs

ruff := $(PYTHON) -m ruff --config $(root)/pyproject.toml

analyze:
	$(PYTHON) -m mypy --config-file $(root)/pyproject.toml

lint:
	$(ruff) check
	$(ruff) format $(src_dir) --check

format:
	$(ruff) check --fix || true
	$(ruff) format

build-manylinux:
	uv run python -m build --wheel
	uv run auditwheel repair dist/*.whl --plat manylinux_2_17_x86_64