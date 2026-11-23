#!/bin/bash
cp -r /work /tmp/p && cd /tmp/p || exit 1
python3 --version
python3 - <<'PY'
import sys
sys.path.insert(0, "mutantes")
import psutil, liveness_clp, rodar_liveness, varredura_k
print("imports ok; psutil", psutil.__version__)
PY
python3 mutantes/rodar_mutantes.py --help | head -3
