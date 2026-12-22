#!/bin/bash
# rodar_reforco.sh -- campanhas ESBMC do reforco (b), 20/12/2026: E3 (phi8min), E4 (bound do uso online), E5 (grupos sem veredito).
# Roda no Git Bash do Windows com o Docker Desktop aberto, a partir de qualquer pasta:
#     bash rodar_reforco.sh 1     # lote 1 (~3 a 10 h; pode rodar de noite)
#     bash rodar_reforco.sh 2     # lote 2 (ate ~16 h; phi10 com 35 arestas e B3.4/B3.5 com 4 h)
# Um conteiner por job, sem rede, 12 GB, pasta monitor/c montada so-leitura. Retoma de onde parou (pula o que ja esta em resultados.csv).
# Acompanhar: tail -f progresso.txt   |   resultado: resultados.csv (coluna "confere" = sim / NAO / inconclusivo)
set -u
export MSYS_NO_PATHCONV=1
LOTE=${1:-1}
AQUI="$(dirname "$(readlink -f "$0")")"
AQUI_W="$(cygpath -w "$AQUI")"; C_W="$(cygpath -w "$AQUI/../../monitor/c")"
ESBMC_W=${ESBMC_W:?defina a pasta do ESBMC 8.5.0 para Linux}
IMG=${IMG:-esbmc-py:24.04}
CSV="$AQUI/resultados.csv"; [ -f "$CSV" ] || echo "id;solver;veredito;esperado;confere;tempo_s;pico_rss_mb;args" > "$CSV"
roda() {   # id solver timeout esperado args...
  local id=$1 s=$2 t=$3 e=$4; shift 4
  grep -q "^$id;$s;" "$CSV" && return
  echo "[$(date '+%F %T')] $id --$s (timeout $t s) ..." >> "$AQUI/progresso.txt"
  docker run --rm --network none --memory 12g --memory-swap 12g \
    -v "$ESBMC_W:/esbmc:ro" -v "$C_W:/work:ro" -v "$AQUI_W:/out" "$IMG" \
    python3 /out/um_job.py "$id" "$s" "$t" "$e" -- "$@" >> "$AQUI/progresso.txt" 2>&1
  local rc=$?
  grep -q "^$id;$s;" "$CSV" || echo "$id;$s;$( [ $rc -eq 137 ] && echo MO || echo "sem linha rc=$rc");$e;inconclusivo;;;$*" >> "$CSV"
}
while IFS=';' read -r id solvers t e args; do
  case "$id" in ''|\#*) continue;; esac
  if [ "$id" = "MUT" ]; then   # mutantes de phi8min: morto = algum dos 3 harnesses FALHA
    for m in 1 2 3 4 5 6 7 8; do
      roda "E3_mut${m}_corpo" z3 900 FALHA harness_phi8min.c phi8min.c monitor_core.c -DMUT=$m --unwind 27 --overflow-check --multi-property
      roda "E3_mut${m}_fronteira" z3 900 FALHA harness_phi8min_fronteira.c phi8min.c monitor_core.c -DMUT=$m --unwind 3 --overflow-check --multi-property
      roda "E3_mut${m}_naofinito" z3 900 FALHA harness_phi8min_naofinito.c phi8min.c monitor_core.c -DMUT=$m --unwind 3 --overflow-check --nan-check --multi-property
    done
    continue
  fi
  for s in $solvers; do roda "$id" "$s" "$t" "$e" $args; done
done < "$AQUI/jobs_lote${LOTE}.txt"
echo "[$(date '+%F %T')] LOTE $LOTE CONCLUIDO" >> "$AQUI/progresso.txt"
echo "pronto: $CSV"
