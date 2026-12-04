/*
 * harness_janela.c -- prova SIMBOLICA (ESBMC) de check_janela_na_fase, que
 * implementa phi1 (P80), phi3 (P50) e as janelas informativas janela_P20/
 * janela_P90 -- as QUATRO usam exatamente a mesma funcao do nucleo (ver
 * monitor.py), entao uma unica prova cobre as quatro por construcao.
 *
 * Faixas assumidas (`__ESBMC_assume`) sao informadas pelo dado REAL da
 * receita 13 (Recipe A): valores em mbar observados em tab_resultados variam de
 * negativos pequenos (ruido de sensor, ex. "-0,00") a algumas centenas nos
 * casos de violacao mais extremos; MIN/MAX de receita ficam tipicamente entre
 * 0 e poucas centenas -- generosamente cobertos abaixo, sem fixar nos
 * numeros de hoje (a prova vale para qualquer receita futura dentro dessas
 * faixas fisicamente plausiveis).
 *
 * PROPRIEDADES PROVADAS (para TODO valor dentro das faixas assumidas, nao so
 * para os 467 casos concretos do teste diferencial -- ver diferencial.c):
 *   1. Sem violacao de limites de array, overflow aritmetico ou divisao por
 *      zero (checagem automatica do ESBMC, --overflow-check).
 *   2. Corretude funcional da janela (soundness): se a funcao diz "nao
 *      violado", o valor REALMENTE esta dentro de [minimo, maximo); se diz
 *      "violado", o valor REALMENTE esta fora -- inclui a fronteira aberta do
 *      MAX (valor == maximo tem de contar como violacao).
 *   3. Completude (ausencia de falso negativo): o registro avaliado e a
 *      PRIMEIRA ocorrencia da fase pedida, e "fase ausente" (-1) so e
 *      devolvido se a fase realmente nao aparece no trace. Junto com (2),
 *      isto implica: se a fase ocorre com valor fora da janela, a funcao
 *      OBRIGATORIAMENTE reporta violacao.
 */

#include "monitor_core.h"

#define MAX_N 8

int nondet_int(void);
double nondet_double(void);

int main(void)
{
    int n = nondet_int();
    int idx_fase = nondet_int();
    double minimo = nondet_double();
    double maximo = nondet_double();
    int states[MAX_N];
    double valor[MAX_N];
    int i;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(idx_fase >= 0 && idx_fase < NUM_PHASES);
    __ESBMC_assume(minimo >= -10.0 && minimo <= 500.0);
    __ESBMC_assume(maximo > minimo && maximo <= 2000.0);

    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        __ESBMC_assume(states[i] >= 0 && states[i] < NUM_PHASES);
        valor[i] = nondet_double();
        __ESBMC_assume(valor[i] >= -50.0 && valor[i] <= 3000.0);
    }

    res = check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_janela_na_fase: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    /* indice_fase valido: -1 (fase ausente) ou dentro do trace */
    __ESBMC_assert(res.indice_fase == -1 || (res.indice_fase >= 0 && res.indice_fase < n),
                    "janela: indice_fase e -1 ou um indice valido do trace");

    if (res.indice_fase >= 0) {
        double v = valor[res.indice_fase];
        if (res.violado == 0) {
            __ESBMC_assert(v >= minimo && v < maximo,
                            "janela: 'nao violado' implica valor REALMENTE dentro de [min, max)");
        } else {
            __ESBMC_assert(res.violado == 1, "janela: ramo de violacao devolve violado == 1 (e nao outro valor)");
            __ESBMC_assert(v < minimo || v >= maximo,
                            "janela: 'violado' implica valor REALMENTE fora de [min, max) -- inclui v==max");
            __ESBMC_assert(res.limite == (v < minimo ? minimo : maximo),
                            "janela: 'limite' e o lado da janela que foi REALMENTE cruzado");
        }
        /* COMPLETUDE: o registro avaliado e de fato a fase pedida, e e a sua
         * PRIMEIRA ocorrencia -- a funcao nao pode "pular" a fase nem avaliar
         * o registro errado. */
        __ESBMC_assert(states[res.indice_fase] == idx_fase,
                        "janela: indice_fase aponta para um registro da fase pedida");
        for (i = 0; i < MAX_N; i++) {
            if (i < res.indice_fase) {
                __ESBMC_assert(states[i] != idx_fase,
                                "janela: indice_fase e a PRIMEIRA ocorrencia da fase no trace");
            }
        }
    } else {
        __ESBMC_assert(res.violado == 0,
                        "janela: fase ausente do trace e sempre vacuamente OK (nao violado)");
        /* COMPLETUDE: "fase ausente" so pode ser devolvido se a fase REALMENTE
         * nao ocorre no trace -- sem isto, uma funcao que sempre devolvesse
         * (0, -1, ...) passaria em todos os asserts acima (falso negativo). */
        for (i = 0; i < MAX_N; i++) {
            if (i < n) {
                __ESBMC_assert(states[i] != idx_fase,
                                "janela: 'fase ausente' implica fase REALMENTE ausente do trace");
            }
        }
    }

    return 0;
}
