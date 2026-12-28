#!/bin/bash
# Python environment, Clay model code and weights. Safe to run again. No root needed.
set -euo pipefail
cd "$(dirname "$0")"; set -a; . ./settings.env; set +a
[ -x venv/bin/python ] || python3.12 -m venv venv
venv/bin/python -m pip install -q -r requirements.txt
venv/bin/python -m pip install -q --no-deps "claymodel @ git+https://github.com/Clay-foundation/model@f14e698f3c237cabf8d28dec669a362d66625381"
F="${CLAY_CKPT:-${COAST_DATA:-$PWD/work}/clay/clay-v1.5.ckpt}"; SUM=21432069250b9b3f9a65ffd0071c5ad56b793247285ab0604edf7f531d4798d0
if [ ! -f "$F" ]; then
  mkdir -p "$(dirname "$F")"
  curl -fL --retry 5 -C - -o "$F.part" https://huggingface.co/made-with-clay/Clay/resolve/70200ebcccdf67bf2a0cb9984c77ddee26c10ed2/v1.5/clay-v1.5.ckpt
  mv "$F.part" "$F"
fi
# the weights are a Python pickle, which can run code when loaded: only this exact file is accepted
echo "$SUM  $F" | sha256sum -c -
venv/bin/python -c "import torch, claymodel, rasterio, duckdb; print('ready; GPU seen by PyTorch:', torch.cuda.is_available())"
