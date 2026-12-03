#!/usr/bin/env bash
# Gera buchi_spot.json com o Spot dentro de um conteiner (o Spot nao roda nativo no Windows).
# Uso, a partir da pasta monitor/ (Git Bash no Windows):   bash buchi_spot/rodar_spot.sh
# Depois, sem Docker:   python gerar_liveness_clp.py && python -m pytest tests/test_buchi_spot.py tests/test_liveness_clp.py
set -euo pipefail
cd "$(dirname "$0")"
IMAGEM=condaforge/miniforge3
SPOT=2.16.3                       # versao fixada (a mesma da rodada de 02/12/2026)
DIGEST=$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGEM" 2>/dev/null || echo "$IMAGEM")
PASTA=$(pwd -W 2>/dev/null || pwd)      # caminho Windows no Git Bash
MSYS_NO_PATHCONV=1 docker run --rm -e IMAGEM_DOCKER="$DIGEST" -v "$PASTA:/w" -w /w "$IMAGEM" bash -lc \
  "conda install -y -q -c conda-forge spot=$SPOT >/dev/null && python -X utf8 gera_buchi_spot.py"
