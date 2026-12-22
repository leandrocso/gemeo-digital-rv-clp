/*
 * harness_phi4_completude.c -- prova SIMBOLICA de check_phi4_duracao_fases,
 * METADE 2/2: COMPLETUDE (ausencia de falso negativo).
 *
 * Propriedade: se a funcao devolve "OK", TODAS as fases do trace sairam
 * dentro do limite; se devolve violacao na posicao i, todas as anteriores
 * estavam conformes (a funcao reporta a PRIMEIRA violacao, sem pular).
 * Sem isto, uma funcao que sempre devolvesse (0, -1, ...) passaria nos
 * asserts de soundness (harness_phi4_soundness.c).
 *
 * TECNICA (por que esta metade e barata): em vez de um laco que repete o
 * assert de completude nas MAX_N posicoes -- que desdobra MAX_N vezes uma
 * subtracao de double + indexacao simbolica t_max_por_fase[s], o que
 * estourou 43 min --, escolhemos UM indice k NAO-DETERMINISTICO e provamos
 * a propriedade para esse k. Como k e livre em [0, MAX_N), provar para um
 * k arbitrario e equivalente a provar para todos (quantificacao universal
 * por indice simbolico) -- nao e uma amostragem.
 *
 * Mesmas premissas de entrada do harness de soundness (states[] livre,
 * MAX_N=8, faixas de tempo generosas).
 */

#include "monitor_core.h"

#define MAX_N 14
#define MAX_ESTADOS 24   /* >= NUM_PASSOS (22): cobre as fases da receita (13) e os passos do CLP (22) */

int nondet_int(void);
double nondet_double(void);

int main(void)
{
    int n = nondet_int();
    int states[MAX_N];
    double t_in[MAX_N];
    double t_out[MAX_N];
    int num_estados = nondet_int();
    double t_max_por_fase[MAX_ESTADOS];
    int i;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(num_estados >= 1 && num_estados <= MAX_ESTADOS);

    for (i = 0; i < MAX_ESTADOS; i++) {
        t_max_por_fase[i] = nondet_double();
        __ESBMC_assume(t_max_por_fase[i] >= 0.0 && t_max_por_fase[i] <= 300.0);
    }
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        /* DE PROPOSITO sem __ESBMC_assume em states[i]: pode vir invalido
         * (fora de 0..num_estados-1) -- e exatamente o caso que a guarda da
         * funcao precisa cobrir. Qualquer int de 32 bits e aceito. */
        t_in[i] = nondet_double();
        __ESBMC_assume(t_in[i] >= 0.0 && t_in[i] <= 1000.0);
        t_out[i] = nondet_double();
        __ESBMC_assume(t_out[i] == TIMESTAMP_INEXISTENTE || (t_out[i] >= 0.0 && t_out[i] <= 1000.0));
    }

    res = check_phi4_duracao_fases(n, states, t_in, t_out, t_max_por_fase, num_estados);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi4_duracao_fases: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    /* COMPLETUDE para um indice k arbitrario (ver cabecalho). */
    {
        int k = nondet_int();
        int ate = (res.indice_fase >= 0) ? res.indice_fase : n;
        __ESBMC_assume(k >= 0 && k < MAX_N);
        if (k < ate) {
            int s = states[k];
            __ESBMC_assert(s >= 0 && s < num_estados,
                            "phi4: registros nao reportados tem indice de fase valido");
            if (s >= 0 && s < num_estados) {
                __ESBMC_assert(t_out[k] != TIMESTAMP_INEXISTENTE,
                                "phi4: registros nao reportados sairam da fase");
                __ESBMC_assert(t_out[k] - t_in[k] <= t_max_por_fase[s],
                                "phi4: registros nao reportados ficaram dentro do limite");
            }
        }
    }

    return 0;
}
