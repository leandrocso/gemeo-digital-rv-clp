#!/bin/bash
# Prova por indução da vivacidade no modelo de passos (Seção 6.4, S6.3). Uso: ESBMC=/caminho/esbmc bash rodar_indutivo.sh [z3|bitwuzla]
# Esperado: base, passo e em1 = SUCCESSFUL; em2, semf1 e os nove mutantes = FAILED.
cd "$(dirname "$0")"; E=${ESBMC:-esbmc}; S=${1:-z3}
r() { local n=$1 e=$2; shift 2; o=$($E harness_liveness_indutivo.c monitor_buchi.c "$@" --unwind 24 --overflow-check --multi-property --$S 2>&1)
      echo "$n | esperado $e | $(grep -a '^VERIFICATION\|properties' <<<"$o" | tr '\n' ' ')"; }
r base SUCCESSFUL -DBASE
r passo SUCCESSFUL
r em1 SUCCESSFUL -DEMERG=1
r em2 FAILED -DEMERG=2
r semf1 FAILED -DSEM_F1
for m in 20 30 40 50 60 70 80 85 90; do r "mutante P$m" FAILED -DMUT_IDX=I_P$m; done
