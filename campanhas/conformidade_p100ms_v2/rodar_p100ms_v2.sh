#!/bin/bash
# v2: mesma campanha, analisador CORRIGIDO e congelado ANTES de rodar (analisa_conformidade_v2.py: passo desabilitado que sai no 1o scan
# nao e atribuido ao BPC1), sementes NOVAS base 8000. A v1 (base 7000) deu 48 divergencias por esse erro de atribuicao.
# Conformidade programa x modelo com o TEMPO de P100 em MILISSEGUNDOS (revisão LC, 06/12/2026).
# Motivo: o programa lê PASSO_100.TEMPO em ms (TimeIsInSecondsFromDV = 0); o gera_scripts.py da v20/v25 gravava 1 a 3 (s),
# e P100 durava no máximo 20 ms, sem chance de emergência (100->0) ou botão de parada (100->40) dentro dele.
# Mesmo protocolo do hold-out v25: verificador CONGELADO, sementes novas (base 8000), 20 scripts "caos" de 600 s + 12 "cobertura" de 900 s.
# Rodar no Git Bash, com o Docker Desktop aberto:   bash rodar_p100ms.sh      (P=8 contêineres; mude com P=4 bash rodar_p100ms.sh)
# Verificador CONGELADO = versao V32 (analisador, plc_model e online_monitor iguais ao hold-out v25; liveness_clp.py mudou SO no
# automato de Buchi, agora do Spot -- ver liveness_clp_v25_para_v32.diff; o grafo/temporizadores que o analisador usa nao mudaram).
# Tempo estimado: ~20 a 40 min (o hold-out v25 levou 1.217 s com P=8).
set -u
export MSYS_NO_PATHCONV=1
H="$(readlink -f "$(dirname "$0")")"
E="$(readlink -f "$H/../../V32")"
C="$E/03_Codigo/rv_monitor"
PKG="$E/03_Codigo/pacote_traducao_fabricante"
PY=${PY:-python}; P=${P:-8}
wp() { cygpath -w "$1" 2>/dev/null || echo "$1"; }
BASE=${BASE:-8000}; NCONF=${NCONF:-20}; NCOB=${NCOB:-12}

echo "== 1) congelamento do verificador"
( cd "$H" && sha256sum -c "$H/CONGELADO.sha256" ) || { echo "ARQUIVO DO VERIFICADOR MUDOU: pare e avise."; exit 1; }

echo "== 2) scripts (semente $BASE+n; P100 em ms)"
rm -rf "$H/conf" "$H/logs"; mkdir -p "$H/conf/scripts" "$H/logs"
cp "$C/conformidade/rodar_conformidade.sh" "$C/conformidade/main_conf.c" "$C/conformidade/rand_driver.inc" "$H/conf/"
sed -e "s/random.Random(1000 + sem)/random.Random($BASE + sem)/" \
    -e "s/r.randint(t0, t1)))/r.randint(t0, t1) * (1000 if p == \"100\" else 1)))/" \
    "$C/conformidade/gera_scripts.py" > "$H/conf/gera_scripts_p100ms.py"
grep -q "random.Random($BASE + sem)" "$H/conf/gera_scripts_p100ms.py" || { echo "nao achei a semente"; exit 1; }
grep -q '1000 if p == "100"' "$H/conf/gera_scripts_p100ms.py" || { echo "nao achei a linha do TEMPO"; exit 1; }
$PY -X utf8 -I "$(wp "$H/conf/gera_scripts_p100ms.py")" "$NCONF" 600 "$(wp "$H/conf/scripts")" caos || exit 1
$PY -X utf8 -I "$(wp "$H/conf/gera_scripts_p100ms.py")" "$NCOB" 900 "$(wp "$H/conf/scripts")" cobertura || exit 1
grep -h "PASSO_100.TEMPO" "$H/conf/scripts/"*.txt | sort | uniq -c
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
( cd "$H" && sha256sum -c "$H/CONGELADO.sha256" ) || { echo "verificador mudou durante a execucao"; exit 1; }
$PY -X utf8 -I "$(wp "$H/analisa_conformidade_v2.py")" --logs "$(wp "$H/logs")" --scripts "$(wp "$H/conf/scripts")" \
    --saida "$(wp "$H/conformidade_p100ms_v2.md")" --csv "$(wp "$H/conformidade_p100ms_v2.csv")"
echo "pronto: $H/conformidade_p100ms_v2.md"
