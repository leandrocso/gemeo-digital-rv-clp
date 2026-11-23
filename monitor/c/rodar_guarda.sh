#!/bin/bash
# rodar_guarda.sh -- provas ESBMC da GUARDA EXPLICITA (Fase 3). Separado de rodar_verificacao.sh e rodar_b4.sh de proposito:
# a suite v19 (monitor_core.c) e as provas do B4 (veredito_b4.c) nao mudam; estas valem para c/guarda.c, que CHAMA o nucleo.
#
#   bash c/rodar_guarda.sh                    # todos os passos
#   SO_PASSOS="G1 G4" bash c/rodar_guarda.sh  # so alguns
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

NUC="guarda.c monitor_core.c"

rodar "G1) as guardas como funcoes puras (prazo, janela de publicacao de 1 s, conjuncao)" harness_guarda.c $NUC -DKIND=1 --unwind 4
rodar "G2) janela e perda: guarda desligada nao acusa; resultado igual ao do nucleo"       harness_guarda.c $NUC -DKIND=2 --unwind 6
rodar "G3) phi8 numa posicao: dispensada -> o nucleo nao acusa; janela de 1 s coerente"    harness_guarda.c $NUC -DKIND=3 --unwind 6
rodar "G4) phi8 no traco: check_phi8_guardado == check_phi4_duracao_fases"                  harness_guarda.c $NUC -DKIND=4 --unwind 8
rodar "G5) phi9: sem ent(P20) nao acusa; check_phi9_guardado == check_phi5_duracao_ciclo"   harness_guarda.c $NUC -DKIND=5 --unwind 8

echo "Concluido."
