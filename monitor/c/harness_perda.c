/*
 * harness_perda.c -- prova SIMBOLICA (ESBMC) de check_perda_maxima, que
 * implementa perda_P30 (teste de pressao) e perda_P60 (teste de vacuo) -- as
 * DUAS usam exatamente a mesma funcao do nucleo (ver monitor.py), entao uma
 * unica prova cobre as duas por construcao.
 *
 * ORIGEM da regra: no codigo do CLP (fabricante, projeto TIA "PROJ_CLP"), o
 * TARGET (`DESEJADO`) de P30/P60 e a PERDA MAXIMA tolerada (limite calculado em
 * relacao a leitura de inicio do passo) e o PV gravado e a perda -- ver
 * monitor_core.py::check_perda_maxima.
 *
 * Faixas assumidas (`__ESBMC_assume`): perdas observadas em tab_resultados vao
 * de ~0 (ruido, ate "-0,00") a ~200 mbar nos casos extremos de falha; TARGET
 * de receita fica em 0,1..10 -- cobertos generosamente abaixo, sem fixar nos
 * numeros de hoje.
 *
 * PROPRIEDADES PROVADAS:
 *   1. Sem violacao de limites de array / overflow aritmetico (checagem
 *      automatica do ESBMC, --overflow-check).
 *   2. Soundness: "nao violado" implica valor <= limite; "violado" implica
 *      valor > limite (fronteira FECHADA: valor == limite satisfaz) e o
 *      `limite` reportado e o proprio limite.
 *   3. Completude (ausencia de falso negativo): o registro avaliado e a
 *      PRIMEIRA ocorrencia da fase pedida, e "fase ausente" (-1) so e devolvido
 *      se a fase realmente nao aparece no trace.
 */

#include "monitor_core.h"

#define MAX_N 8

int nondet_int(void);
double nondet_double(void);

int main(void)
{
    int n = nondet_int();
    int idx_fase = nondet_int();
    double limite = nondet_double();
    int states[MAX_N];
    double valor[MAX_N];
    int i;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(idx_fase >= 0 && idx_fase < NUM_PHASES);
    __ESBMC_assume(limite >= 0.0 && limite <= 500.0);

    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        __ESBMC_assume(states[i] >= 0 && states[i] < NUM_PHASES);
        valor[i] = nondet_double();
        __ESBMC_assume(valor[i] >= -50.0 && valor[i] <= 3000.0);
    }

    res = check_perda_maxima(n, states, valor, idx_fase, limite);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_perda_maxima: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    __ESBMC_assert(res.indice_fase == -1 || (res.indice_fase >= 0 && res.indice_fase < n),
                    "perda: indice_fase e -1 ou um indice valido do trace");
    __ESBMC_assert(res.limite == limite, "perda: 'limite' e sempre o limite recebido");

    if (res.indice_fase >= 0) {
        double v = valor[res.indice_fase];
        __ESBMC_assert(res.valor_observado == v, "perda: valor_observado e o valor REAL do registro avaliado");
        if (res.violado == 0) {
            __ESBMC_assert(v <= limite,
                            "perda: 'nao violado' implica perda REALMENTE <= limite (fronteira fechada)");
        } else {
            __ESBMC_assert(res.violado == 1, "perda: ramo de violacao devolve violado == 1 (e nao outro valor)");
            __ESBMC_assert(v > limite,
                            "perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola)");
        }
        /* COMPLETUDE: o registro avaliado e de fato a fase pedida, e e a sua
         * PRIMEIRA ocorrencia. */
        __ESBMC_assert(states[res.indice_fase] == idx_fase,
                        "perda: indice_fase aponta para um registro da fase pedida");
        for (i = 0; i < MAX_N; i++) {
            if (i < res.indice_fase) {
                __ESBMC_assert(states[i] != idx_fase,
                                "perda: indice_fase e a PRIMEIRA ocorrencia da fase no trace");
            }
        }
    } else {
        __ESBMC_assert(res.violado == 0, "perda: fase ausente do trace e sempre vacuamente OK");
        /* COMPLETUDE: "fase ausente" so se a fase REALMENTE nao ocorre. */
        for (i = 0; i < MAX_N; i++) {
            if (i < n) {
                __ESBMC_assert(states[i] != idx_fase,
                                "perda: 'fase ausente' implica fase REALMENTE ausente do trace");
            }
        }
    }

    return 0;
}
