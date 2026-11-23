#!/bin/bash
# rodar_fase4.sh -- duas provas NOVAS da Fase 4 (lacunas reveladas pelos mutantes M4 e M5c). Separado de rodar_verificacao.sh e rodar_b4.sh de proposito:
# a suite v19 (528), o B4 (438) e a guarda (158) nao mudam; estas duas provas sao ACRESCENTADAS depois da analise de mutacao.
#
#   bash c/rodar_fase4.sh                     # todos os passos
#   SO_PASSOS="F1" bash c/rodar_fase4.sh      # so um
#   TIMEOUT=900                               # segundos por passo (regra 7: passou disso = "TO")
# O ESBMC e achado como em rodar_b4.sh (variavel ESBMC, pasta ao lado de Seminario, caminho absoluto, PATH).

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

rodar "F1) phi8: fronteira exata do prazo (violado <=> duracao > limite; dur == limite nao viola)" harness_phi8_fronteira.c monitor_core.c --unwind 6
rodar "F2) guarda de phi9 == ent(P20) (definicao exata da guarda)"                                  harness_guarda_phi9_def.c guarda.c monitor_core.c --unwind 6

echo "Concluido."
