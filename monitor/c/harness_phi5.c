/*
 * harness_phi5.c -- prova SIMBOLICA de check_phi5_duracao_ciclo.
 *
 * Faixas informadas pelo dado REAL da receita 13 (Recipe A): T_ciclo_max
 * calibrado empiricamente ficou em ~285-288s para os dois circuitos;
 * TEMPOTESTE observado variou de valores negativos (anomalia confirmada no
 * banco, ver README) ate um outlier de 3031s. Usamos faixas mais generosas
 * abaixo para a prova nao depender dos numeros exatos de hoje.
 *
 * Prova soundness ("violado" implica duracao real acima do limite) e
 * COMPLETUDE: o ramo devolvido (nao avaliavel / PROCESS_END atingido /
 * PROCESS_END nunca atingido) e conferido contra uma busca independente no
 * proprio trace, entao a funcao nao pode esconder uma violacao.
 */

#include "monitor_core.h"

#define MAX_N 8

int nondet_int(void);
double nondet_double(void);

int main(void)
{
    int n = nondet_int();
    int states[MAX_N];
    double t_in[MAX_N];
    double t_out[MAX_N];
    double t_ciclo_max = nondet_double();
    int i, p, q;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(t_ciclo_max > 0.0 && t_ciclo_max <= 1000.0);

    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        __ESBMC_assume(states[i] >= 0 && states[i] < NUM_PHASES);
        t_in[i] = nondet_double();
        __ESBMC_assume(t_in[i] >= -1200.0 && t_in[i] <= 4000.0);  /* cobre a anomalia real de TEMPOTESTE negativo */
        t_out[i] = nondet_double();
        __ESBMC_assume(t_out[i] == TIMESTAMP_INEXISTENTE || (t_out[i] >= -1200.0 && t_out[i] <= 4000.0));
    }

    res = check_phi5_duracao_ciclo(n, states, t_in, t_out, IDX_P20, IDX_PROCESS_END, t_ciclo_max);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi5_duracao_ciclo: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    __ESBMC_assert(res.indice_fase == -1 || (res.indice_fase >= 0 && res.indice_fase < n),
                    "phi5: indice_fase e -1 ou um indice valido do trace");

    if (res.violado == 0 && res.indice_fase >= 0) {
        __ESBMC_assert(res.valor_observado <= t_ciclo_max,
                        "phi5: 'nao violado' com PROCESS_END atingido implica duracao REALMENTE dentro do limite");
    }
    if (res.violado == 1 && res.indice_fase >= 0) {
        __ESBMC_assert(res.valor_observado > t_ciclo_max,
                        "phi5: 'violado' com PROCESS_END atingido implica duracao REALMENTE acima do limite");
    }

    /* COMPLETUDE: o caso devolvido corresponde ao trace REAL. Localiza
     * independentemente a primeira entrada em P20 (p) e o primeiro
     * PROCESS_END depois dela (q), e exige que a funcao tenha escolhido o
     * ramo certo -- sem isto, uma funcao que sempre devolvesse (0, -1, ...)
     * ("P20 ausente, nao avaliavel") passaria nos asserts acima. */
    p = -1;
    for (i = 0; i < MAX_N; i++) {
        if (i < n && p == -1 && states[i] == IDX_P20) p = i;
    }
    q = -1;
    for (i = 0; i < MAX_N; i++) {
        if (p >= 0 && i >= p && i < n && q == -1 && states[i] == IDX_PROCESS_END) q = i;
    }

    if (p == -1) {
        __ESBMC_assert(res.violado == 0 && res.indice_fase == -1,
                        "phi5: P20 ausente implica 'nao avaliavel' (0, -1)");
    } else if (q >= 0) {
        __ESBMC_assert(res.indice_fase == q,
                        "phi5: indice_fase e o PRIMEIRO PROCESS_END apos a primeira entrada em P20");
        __ESBMC_assert(res.valor_observado == t_in[q] - t_in[p],
                        "phi5: valor_observado e a duracao REAL de P20 ate PROCESS_END");
    } else {
        __ESBMC_assert(res.violado == 1 && res.indice_fase == -1,
                        "phi5: P20 presente sem PROCESS_END depois implica violacao (caso b)");
    }

    return 0;
}
