#!/bin/bash
# rodar_b4.sh -- provas ESBMC do veredito de 4 valores (B4), Fase 2. Separado de rodar_verificacao.sh de proposito:
# a suite v19 (528 propriedades, monitor_core.c) nao muda; estas provas valem para c/veredito_b4.c, que CHAMA o nucleo.
#
#   bash c/rodar_b4.sh                       # todos os passos
#   SO_PASSOS="B1 B2.4" bash c/rodar_b4.sh   # so alguns
#   TIMEOUT=900                              # segundos por passo (regra 7: passou disso = "TO")
# O ESBMC e achado como em rodar_verificacao.sh (variavel ESBMC, pasta ao lado de Seminario, caminho absoluto, PATH).

set -u
AQUI="$(cd "$(dirname "$0")" && pwd)"
ESBMC_ABS=""
for cand in "${ESBMC:-}" "$AQUI/../../../../../ESBMC/release/bin/esbmc.exe" "$ESBMC_ABS" "$(command -v esbmc 2>/dev/null || true)"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then ESBMC="$cand"; break; fi
done
if [ -z "${ESBMC:-}" ] || [ ! -x "$ESBMC" ]; then
    echo "ERRO: ESBMC nao encontrado. Defina: export ESBMC=/caminho/para/esbmc.exe" >&2
    exit 1
fi
cd "$AQUI"
T="${TIMEOUT:-900}"

rodar() {
    local nome="$1"; shift
    local id="${nome%%)*}"
    if [ -n "${SO_PASSOS:-}" ] && [[ " $SO_PASSOS " != *" $id "* ]]; then return; fi
    echo "=============================================================="
    echo "== $nome"
    echo "=============================================================="
    local t0=$(date +%s)
    local saida
    saida=$(timeout "$T" "$ESBMC" "$@" --overflow-check --multi-property 2>&1)
    local rc=$?
    echo "$saida" | tail -6
    local t1=$(date +%s)
    if [ "$rc" -eq 124 ]; then echo "** TO: passou de $T s (regra 7)"; fi
    echo "-- tempo: $((t1 - t0))s"
    echo
}

NUC="veredito_b4.c monitor_core.c"

rodar "B1) combinadores B4 (safety, guarded_safety, resposta_com_prazo; irrevogabilidade, cadeia, conjuncao)" \
    harness_b4.c $NUC --unwind 4
rodar "B2.1) janela sobre o traco (phi1/3/5/6)"          harness_b4_traco.c $NUC -DQUAL=1 --unwind 10
rodar "B2.2) perda sobre o traco (phi2/4)"                harness_b4_traco.c $NUC -DQUAL=2 --unwind 10
rodar "B2.3) phi7 sobre o ciclo"                          harness_b4_traco.c $NUC -DQUAL=3 --unwind 10
rodar "B2.4) phi8 (prazo por passo) sobre o traco"        harness_b4_traco.c $NUC -DQUAL=4 --unwind 10
rodar "B2.5) phi9 (prazo do ciclo) sobre o traco"         harness_b4_traco.c $NUC -DQUAL=5 --unwind 10
rodar "B2.6) phi10 (transicoes) sobre o traco"            harness_b4_traco.c $NUC -DQUAL=6 --unwind 10
rodar "B3.1) irrevogabilidade sobre o prefixo: janela"    harness_b4_traco.c $NUC -DQUAL=1 -DEXT=1 --unwind 10
# B3.4/B3.5: com MAX_N=4, MAX_N=3 e MAX_N=2 (8 estados) passaram de 900 s (TO, 11/11/2026). Com MAX_N=2 e 3 estados (prefixo de 1 registro + 1 registro novo)
# a prova exercita o crescimento do tempo; para n >= 3 o argumento e por inducao no loop do nucleo (ver LEIA no relatorio).
rodar "B3.4) irrevogabilidade sobre o prefixo: phi8 (MAX_N=2, NUM_EST=3)" harness_b4_traco.c $NUC -DQUAL=4 -DEXT=1 -DMAX_N=2 -DNUM_EST=3 --unwind 10
rodar "B3.5) irrevogabilidade sobre o prefixo: phi9 (MAX_N=2, NUM_EST=3)" harness_b4_traco.c $NUC -DQUAL=5 -DEXT=1 -DMAX_N=2 -DNUM_EST=3 --unwind 10
rodar "B3.6) irrevogabilidade sobre o prefixo: phi10"     harness_b4_traco.c $NUC -DQUAL=6 -DEXT=1 --unwind 10
# Diferencial Python x C, uma condicao por compilacao (o harness unico com os 240 casos passou de 300 s).
rodar "B4.0) diferencial Python x C: combinadores (todas as combinacoes)" harness_b4_diferencial.c $NUC -DKIND=0 --unwind 90
rodar "B4.1) diferencial Python x C: janela"              harness_b4_diferencial.c $NUC -DKIND=1 --unwind 60
rodar "B4.2) diferencial Python x C: perda"               harness_b4_diferencial.c $NUC -DKIND=2 --unwind 60
rodar "B4.3) diferencial Python x C: phi7"                harness_b4_diferencial.c $NUC -DKIND=3 --unwind 60
rodar "B4.4) diferencial Python x C: phi8"                harness_b4_diferencial.c $NUC -DKIND=4 --unwind 60
rodar "B4.5) diferencial Python x C: phi9"                harness_b4_diferencial.c $NUC -DKIND=5 --unwind 60
rodar "B4.6) diferencial Python x C: phi10"               harness_b4_diferencial.c $NUC -DKIND=6 --unwind 60

echo "Concluido."
