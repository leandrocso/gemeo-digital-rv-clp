#!/bin/bash
# Hold-out do teste de conformidade programa x modelo (parecer v24): scripts NOVOS, com sementes que o verificador nunca viu,
# e verificador CONGELADO (SHA-256 conferido antes da analise). Rodar no Git Bash, com o Docker Desktop aberto:
#     bash rodar_holdout.sh            (P=8 conteineres em paralelo; mude com P=4 bash rodar_holdout.sh)
# Etapas: 1) confere o congelamento  2) gera os scripts  3) roda no Docker (sem rede)  4) analisa com o verificador congelado.
# Tempo estimado: 30 a 60 min no total. A conta parte da injecao v23 (~6 min por script por conteiner) e nao foi medida para este conjunto.
set -u
export MSYS_NO_PATHCONV=1
H="$(readlink -f "$(dirname "$0")")"
E="$(readlink -f "$H/../..")"                                   # Entrega_v20
C="$E/03_Codigo/rv_monitor"
PKG="$E/03_Codigo/programa_clp_em_C_fabricante/plc_pc25a01_sim"
PY=${PY:-python}; P=${P:-8}
# python do Windows nao abre caminhos /c/... com MSYS_NO_PATHCONV=1: converte com cygpath (no Linux, cygpath nao existe e o caminho passa igual)
wp() { cygpath -w "$1" 2>/dev/null || echo "$1"; }
BASE=${BASE:-5000}          # v20 usou 1000+semente; o hold-out usa 5000+semente (sem sobreposicao com 1..40)
NCONF=${NCONF:-20}; NCOB=${NCOB:-12}

echo "== 1) congelamento do verificador"
( cd "$C" && sha256sum -c "$H/CONGELADO.sha256" ) || { echo "ARQUIVO DO VERIFICADOR MUDOU desde o congelamento: pare e avise."; exit 1; }

echo "== 2) scripts (base de semente $BASE: $NCONF conf de 600 s + $NCOB cob de 900 s)"
mkdir -p "$H/conf/scripts" "$H/logs"
cp "$C/conformidade/rodar_conformidade.sh" "$C/conformidade/main_conf.c" "$C/conformidade/rand_driver.inc" "$H/conf/"
sed "s/random.Random(1000 + sem)/random.Random($BASE + sem)/" "$C/conformidade/gera_scripts.py" > "$H/conf/gera_scripts_holdout.py"
grep -q "random.Random($BASE + sem)" "$H/conf/gera_scripts_holdout.py" || { echo "nao achei a semente em gera_scripts.py"; exit 1; }
$PY -X utf8 -I "$(wp "$H/conf/gera_scripts_holdout.py")" "$NCONF" 600 "$(wp "$H/conf/scripts")" caos || exit 1
$PY -X utf8 -I "$(wp "$H/conf/gera_scripts_holdout.py")" "$NCOB" 900 "$(wp "$H/conf/scripts")" cobertura || exit 1
ls "$H/conf/scripts" | wc -l

echo "== 3) Docker (esbmc-gcc:24.04, --network none), $P conteineres"
HW="$(cygpath -w "$H")"; PW="$(cygpath -w "$PKG")"
t0=$(date +%s)
for K in $(seq 0 $((P-1))); do
  docker run --rm --network none --memory 1g -e W=$P -e K=$K -e PAT='*' \
    -v "$PW:/pkg:ro" -v "$HW\\conf:/conf:ro" -v "$HW\\logs:/out" \
    esbmc-gcc:24.04 bash /conf/rodar_conformidade.sh > "$H/logs/_worker_$K.txt" 2>&1 &
done
wait
echo "parede: $(( $(date +%s) - t0 )) s" | tee "$H/logs/_tempo.txt"

echo "== 4) analise com o verificador congelado"
( cd "$C" && sha256sum -c "$H/CONGELADO.sha256" ) || { echo "verificador mudou durante a execucao"; exit 1; }
$PY -X utf8 -I "$(wp "$C/conformidade/analisa_conformidade.py")" --logs "$(wp "$H/logs")" --scripts "$(wp "$H/conf/scripts")" \
    --saida "$(wp "$H/conformidade_holdout_v25.md")" --csv "$(wp "$H/conformidade_holdout_v25.csv")"
echo "pronto: $H/conformidade_holdout_v25.md"
