#!/bin/bash
# rodar_verificacao.sh -- roda o teste diferencial + as 10 verificacoes ESBMC
# (Fase 2) e imprime um resumo. Sem `make` disponivel no ambiente -- este
# script e o "Makefile" de fato deste projeto.
#
# Acha o ESBMC sozinho (ordem abaixo); se precisar, force com:  export ESBMC=/caminho/esbmc.exe
# Nao ha compilador C no ambiente (sem gcc/clang/WSL) -- o proprio ESBMC serve
# de executor do teste diferencial, ja que os dados la sao 100% concretos.

set -u
# Localiza o ESBMC, nesta ordem: variavel ESBMC; pasta ESBMC ao lado da pasta Seminario (layout da pasta Defesa);
# caminho absoluto desta maquina; esbmc no PATH. (O padrao antigo apontava para uma pasta "Old Files" que nao existe.)
AQUI="$(cd "$(dirname "$0")" && pwd)"
ESBMC_ABS=""
for cand in "${ESBMC:-}" "$AQUI/../../../../../ESBMC/release/bin/esbmc.exe" "$ESBMC_ABS" "$(command -v esbmc 2>/dev/null || true)"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then ESBMC="$cand"; break; fi
done
if [ -z "${ESBMC:-}" ] || [ ! -x "$ESBMC" ]; then
    echo "ERRO: ESBMC nao encontrado. Defina: export ESBMC=/caminho/para/esbmc.exe" >&2
    exit 1
fi
cd "$(dirname "$0")"

# SO_PASSOS="4a 4b 5" roda so esses passos (padrao: todos).
# NAN_CHECK: flag de NaN usada em cada passo (padrao --nan-check; vazio nos passos de phi4 -- ver nota abaixo).
rodar() {
    local nome="$1"; shift
    local id="${nome%%)*}"
    if [ -n "${SO_PASSOS:-}" ] && [[ " $SO_PASSOS " != *" $id "* ]]; then return; fi
    echo "=============================================================="
    echo "== $nome"
    echo "=============================================================="
    local t0=$(date +%s)
    "$ESBMC" "$@" --overflow-check ${NAN_CHECK---nan-check} --multi-property 2>&1 | tail -6
    local t1=$(date +%s)
    echo "-- tempo: $((t1 - t0))s"
    echo
}

rodar "1) Teste diferencial (casos reais: janela+perda+phi2+phi5)" \
    diferencial.c monitor_core.c --unwind 470

rodar "2) phi1/phi3/janela_P20/janela_P90 (check_janela_na_fase, simbolico)" \
    harness_janela.c monitor_core.c --unwind 10

rodar "2b) perda_P30/perda_P60 (check_perda_maxima, simbolico)"     harness_perda.c monitor_core.c --unwind 10

rodar "3) phi2 (check_falha_nao_reportada, simbolico)" \
    harness_phi2.c monitor_core.c --unwind 5

# NOTA (phi4 sem --nan-check): com --nan-check a prova de phi4 nao terminou em 35 min (sem ele: ~10 min),
# porque cada subtracao em ponto flutuante ganha uma propriedade extra. Ela e dispensavel aqui: o nucleo
# rejeita t_in/t_out/limite NaN ou infinitos ANTES da subtracao (monitor_core.c, "nao_finito"), e
# harness_naofinito.c -- rodado COM --nan-check -- prova essa guarda. Duas finitas nao produzem NaN, e o
# estouro para infinito segue coberto por --overflow-check.
# phi4 e provada em DUAS metades (o harness unico, com a completude em laco sobre
# as MAX_N posicoes, nao terminou em 43 min): seguranca+soundness e completude.
NAN_CHECK= rodar "4a) phi4 SOUNDNESS (check_phi4_duracao_fases, simbolico -- so sintetico)" \
    harness_phi4_soundness.c monitor_core.c --unwind 27

NAN_CHECK= rodar "4b) phi4 COMPLETUDE (check_phi4_duracao_fases, indice simbolico k)" \
    harness_phi4_completude.c monitor_core.c --unwind 27

rodar "5) phi5 (check_phi5_duracao_ciclo, simbolico)" \
    harness_phi5.c monitor_core.c --unwind 10

rodar "6) phi6 (check_phi6_sequencia_ativa, simbolico)" \
    harness_phi6.c monitor_core.c --unwind 15

rodar "7) phi6 ONLINE -- transicoes do CLP (check_transicoes_validas, simbolico)" \
    harness_transicoes.c monitor_core.c --unwind 14

rodar "8) NaN e infinito = violacao (janela, perda, phi4, phi5 -- simbolico, double SEM faixa)" \
    harness_naofinito.c monitor_core.c --unwind 6

echo "Concluido."
