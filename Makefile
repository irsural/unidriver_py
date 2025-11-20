root := $(shell dirname $(realpath $(firstword $(MAKEFILE_LIST))))

export PYTHONPATH=$(root)

uv_run := uv run --no-python-downloads
num_of_proc := $(shell nproc)
src_dirname=unidriver_py
src_dir := $(root)/$(src_dirname)

docs_root := $(root)/docs
docs_build_folder := $(root)/build/docs

ruff := $(uv_run) -m ruff --config $(root)/pyproject.toml

analyze:
	$(uv_run) -m mypy --config-file $(root)/pyproject.toml

lint:
	$(ruff) check
	$(ruff) format $(src_dir) --check

format:
	$(ruff) check --fix || true
	$(ruff) format

build-wheel:
	$(uv_run) -m cibuildwheel --output-dir wheelhouse