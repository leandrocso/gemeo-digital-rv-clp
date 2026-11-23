#!/bin/bash
# rodar_mutantes.sh [P] [ids...] -- roda o driver de conformidade (rodar_conformidade.sh, SEM alteracao) sobre o original e cada mutante.
# Um conteiner por variante (esbmc-gcc:24.04 = 08_Ambiente/run/Dockerfile.gcc), sem rede; P variantes em paralelo (padrao 8).
# Cada conteiner: W=1 K=0 PAT='*' -> os 10 scripts de _trabalho/conf/scripts (cob_001..005, conf_001..005), na mesma ordem.
# Montagens: /pkg = _trabalho/pkg/<id> (copia do pacote com o blocks.c do mutante, ro), /conf = _trabalho/conf (ro), /out = logs/<id>.
set -u
export MSYS_NO_PATHCONV=1
R="$(readlink -f "$(dirname "$0")/..")"
RW="$(cygpath -w "$R")"
P=${1:-8}; shift || true
IDS="${*:-$(ls "$R/_trabalho/pkg")}"
um() {
  id="$1"
  [ -f "$R/logs/$id/.ok" ] && return 0
  mkdir -p "$R/logs/$id"
  t0=$(date +%s)
  docker run --rm --network none --memory 1g -e W=1 -e K=0 -e PAT='*' \
    -v "$RW\\_trabalho\\pkg\\$id:/pkg:ro" -v "$RW\\_trabalho\\conf:/conf:ro" -v "$RW\\logs\\$id:/out" \
    esbmc-gcc:24.04 bash /conf/rodar_conformidade.sh > "$R/logs/$id/_execucao.txt" 2>&1
  rc=$?
  echo "$id;rc=$rc;$(( $(date +%s) - t0 )) s" >> "$R/logs/_tempos.csv"
  [ $rc -eq 0 ] && touch "$R/logs/$id/.ok"
}
export -f um; export R RW
printf '%s\n' $IDS | xargs -P "$P" -I{} bash -c 'um {}'
echo "FIM $(date '+%F %T')" >> "$R/logs/_tempos.csv"
