#!/bin/bash
# isola_memoria.sh <solver> -- roda UM A UM os casos em que o Bitwuzla encerrou sem veredito (4b, 5, B3.4, B3.5), com limite de 900 s e a memoria de pico medida
# (amostragem do RSS do esbmc a cada 1 s). O contêiner deve ter limite de memoria (ex.: --memory 12g): se o kernel matar o esbmc, o caso e classificado MO.
# Montagens: /esbmc (ro), /work (projeto, ro), /out (resultados, rw)
S="$1"; OUT="/out/$S/isolado"; mkdir -p "$OUT"
rm -rf /tmp/proj && cp -r /work /tmp/proj && cd /tmp/proj/c || exit 1
NUC="veredito_b4.c monitor_core.c"
caso() {  # caso <id> <args...>
  local id="$1"; shift
  local f="$OUT/$id.txt"
  : > "$f"
  ( while sleep 1; do ps -o rss= -C esbmc 2>/dev/null | sort -n | tail -1 >> "$OUT/$id.rss"; done ) &
  local amost=$!
  rm -f "$OUT/$id.rss"
  local t0=$(date +%s)
  timeout 900 /esbmc/bin/esbmc "$@" --$S > "$f" 2>&1
  local rc=$?
  kill $amost 2>/dev/null
  local seg=$(( $(date +%s) - t0 ))
  local pico=$(sort -n "$OUT/$id.rss" 2>/dev/null | tail -1)
  local ver="sem veredito"
  grep -q "VERIFICATION SUCCESSFUL" "$f" && ver="OK"
  grep -q "VERIFICATION FAILED" "$f" && ver="falha"
  grep -qE "([1-9][0-9]*) of [0-9]+ properties failed" "$f" && ver="falha"
  [ $rc -eq 124 ] && ver="TO"
  [ $rc -eq 137 ] && ver="MO (morto pelo kernel, rc=137)"
  echo "$id;$S;$ver;rc=$rc;$seg s;pico_rss_mb=$(( ${pico:-0} / 1024 ))" | tee -a "$OUT/resumo.csv"
}
echo "caso;solver;veredito;rc;tempo;pico" > "$OUT/resumo.csv"
caso 4b_phi4_completude harness_phi4_completude.c monitor_core.c --unwind 27 --overflow-check --multi-property
caso 5_phi5 harness_phi5.c monitor_core.c --unwind 10 --overflow-check --nan-check --multi-property
caso B3.4_phi8 harness_b4_traco.c $NUC -DQUAL=4 -DEXT=1 -DMAX_N=2 -DNUM_EST=3 --unwind 10 --overflow-check --multi-property
caso B3.5_phi9 harness_b4_traco.c $NUC -DQUAL=5 -DEXT=1 -DMAX_N=2 -DNUM_EST=3 --unwind 10 --overflow-check --multi-property
echo "ISOLAMENTO CONCLUIDO ($S)" >> "$OUT/resumo.csv"
