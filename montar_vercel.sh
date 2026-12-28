#!/bin/sh
# Build da Vercel: baixa os artigos do arXiv e monta o índice, que vai junto com a API.
set -e
cd backend
if command -v uv >/dev/null 2>&1; then
  uv run --no-project --with "pypdf==7.4.2" python -m astrofisica_ai.build_index
else
  python3 -m pip install -q --target /tmp/pacotes "pypdf==7.4.2"
  PYTHONPATH=/tmp/pacotes python3 -m astrofisica_ai.build_index
fi
rm -rf data/pdfs
test -s data/index/chunks.json
