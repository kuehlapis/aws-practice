#!/bin/sh
# Builds build/worker: worker.py plus Pillow for Linux (Lambda), whatever OS this runs on.
set -e
rm -rf build/worker && mkdir -p build/worker
uv pip install --target build/worker --python-platform x86_64-manylinux2014 \
  --python-version 3.12 --only-binary :all: pillow
cp src/worker.py build/worker/worker.py
