/*
 * harness_transicoes.c -- prova SIMBOLICA (ESBMC) de check_transicoes_validas, a
 * phi6 do monitor ONLINE (relacao de transicao do grafo do CLP -- ver
 * plc_model.py e monitor_core.py).
 *
 * Faixas (`__ESBMC_assume`): estados = indices densos de passo, 0..21 (22 passos
 * do CLP); trace de ate 6 passos; grafo de ate 6 arestas -- o suficiente para
 * exercitar todos os caminhos do laco (a prova vale para QUALQUER grafo e trace
 * dentro destes limites; o grafo real tem ~35 arestas).
 *
 * PROPRIEDADES PROVADAS:
 *   1. Sem violacao de limites de array / overflow (--overflow-check).
 *   2. SOUNDNESS: "violado" implica um motivo REAL -- primeiro passo diferente de
 *      `inicial`, ou um par consecutivo que NAO esta no grafo -- e os campos
 *      (indice, valor_observado, limite) descrevem esse motivo.
 *   3. COMPLETUDE (sem falso negativo): "nao violado" implica que o primeiro passo
 *      e `inicial` (quando exigido) e que TODO par consecutivo esta no grafo; e a
 *      violacao reportada e a PRIMEIRA (todos os pares anteriores estavam no grafo).
 */

#include "monitor_core.h"

#define MAX_N 14
#define MAX_E 35
#define NUM_PASSOS 22

int nondet_int(void);

int main(void)
{
    int n = nondet_int();
    int ne = nondet_int();
    int inicial = nondet_int();
    int states[MAX_N];
    int ef[MAX_E];
    int et[MAX_E];
    int i;
    int k;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(ne >= 0 && ne <= MAX_E);
    __ESBMC_assume(inicial >= -1 && inicial < NUM_PASSOS);
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        __ESBMC_assume(states[i] >= 0 && states[i] < NUM_PASSOS);
    }
    for (k = 0; k < MAX_E; k++) {
        ef[k] = nondet_int();
        __ESBMC_assume(ef[k] >= 0 && ef[k] < NUM_PASSOS);
        et[k] = nondet_int();
        __ESBMC_assume(et[k] >= 0 && et[k] < NUM_PASSOS);
    }

    res = check_transicoes_validas(n, states, ef, et, ne, inicial);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_transicoes_validas: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    __ESBMC_assert(res.indice_fase == -1 || (res.indice_fase >= 0 && res.indice_fase < n),
                    "transicoes: indice e -1 ou uma posicao valida do trace");
    __ESBMC_assert((res.violado == 1) == (res.indice_fase >= 0),
                    "transicoes: violacao sempre aponta uma posicao; 'OK' sempre devolve -1");

    /* Para cada posicao j>=1: o par (states[j-1], states[j]) esta no grafo? */
    if (res.violado == 0) {
        /* COMPLETUDE do "OK" */
        if (n > 0 && inicial >= 0) {
            __ESBMC_assert(states[0] == inicial, "transicoes: 'OK' implica primeiro passo == inicial");
        }
        for (i = 1; i < MAX_N; i++) {
            if (i < n) {
                int achou = 0;
                for (k = 0; k < MAX_E; k++) {
                    if (k < ne && ef[k] == states[i - 1] && et[k] == states[i]) {
                        achou = 1;
                    }
                }
                __ESBMC_assert(achou == 1, "transicoes: 'OK' implica TODO par consecutivo no grafo");
            }
        }
    } else if (res.indice_fase == 0) {
        __ESBMC_assert(n > 0 && inicial >= 0 && states[0] != inicial,
                        "transicoes: violacao em 0 so se o primeiro passo difere de `inicial`");
        __ESBMC_assert(res.valor_observado == (double)states[0] && res.limite == (double)inicial,
                        "transicoes: campos da violacao de inicio descrevem o passo visto e o exigido");
    } else {
        int j = res.indice_fase;
        int achou = 0;
        if (inicial >= 0) {
            __ESBMC_assert(states[0] == inicial, "transicoes: violacao de par so se o inicio estava correto");
        }
        for (k = 0; k < MAX_E; k++) {
            if (k < ne && ef[k] == states[j - 1] && et[k] == states[j]) {
                achou = 1;
            }
        }
        __ESBMC_assert(achou == 0, "transicoes: 'violado' implica par REALMENTE fora do grafo");
        __ESBMC_assert(res.valor_observado == (double)states[j] && res.limite == (double)states[j - 1],
                        "transicoes: campos da violacao de par descrevem destino e origem");
        /* PRIMEIRA violacao: todos os pares anteriores estavam no grafo */
        for (i = 1; i < MAX_N; i++) {
            if (i < j) {
                int ok = 0;
                for (k = 0; k < MAX_E; k++) {
                    if (k < ne && ef[k] == states[i - 1] && et[k] == states[i]) {
                        ok = 1;
                    }
                }
                __ESBMC_assert(ok == 1, "transicoes: pares ANTERIORES ao reportado estavam no grafo (primeira violacao)");
            }
        }
    }

    return 0;
}
