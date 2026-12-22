#!/bin/bash
# Conferência da vivacidade no Spin 6.5.2 (S6.4). Uso: bash rodar_spin.sh. Esperado: errors 0 nas três primeiras e em EMERG=1; errors 1 nas demais.
P="$(cd "$(dirname "$0")" && pwd)/clp.pml"
r() { d=$(mktemp -d); cp "$P" "$d"; ( cd "$d"; spin -a "$@" clp.pml >/dev/null 2>&1; gcc -O2 -o pan pan.c 2>/dev/null; ./pan -a -m100000 > r 2>&1
      echo "$* | $(grep -o 'errors: [0-9]*' r) | $(grep 'states, stored' r)" ); }
for w in 1 3 30; do r -DW=$w; done
r -DW=0
for m in 20 30 40 50 60 70 80 85 90; do r -DW=3 -DMUT=$m; done
r -DW=3 -DEMERG=1; r -DW=3 -DEMERG=2
