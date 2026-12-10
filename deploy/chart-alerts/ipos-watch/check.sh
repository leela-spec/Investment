#!/bin/sh
# Lint and type gate of ipos/alerts (R1 F14). Run from the repo root. Never touches the repo pyproject.toml or .venv.
#   sh deploy/chart-alerts/ipos-watch/check.sh          # ruff + mypy
# ruff reads [tool.ruff] only from a file named pyproject.toml, so the tools file is copied under that name to a temp dir.
set -eu
here="deploy/chart-alerts/ipos-watch"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp "$here/pyproject-tools.toml" "$tmp/pyproject.toml"
run() { uv run --no-project --python 3.12 --with-requirements "$here/requirements.txt" --with ruff --with mypy --with types-requests --with types-PyYAML "$@"; }
run ruff check --config "$tmp/pyproject.toml" ipos/alerts
run mypy --config-file "$here/pyproject-tools.toml"
