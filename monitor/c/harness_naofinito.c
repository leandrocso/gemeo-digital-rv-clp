/*
 * harness_naofinito.c -- prova SIMBOLICA de que NaN e +-infinito sao VIOLACAO.
 *
 * Os demais harnesses restringem todo `double` a uma faixa finita (`__ESBMC_assume`),
 * o que exclui NaN e infinito por construcao. Este harness faz o contrario: o
 * dado (valor de processo ou timestamp) e um `double` SEM faixa, com a unica
 * premissa de ser NAO FINITO (NaN, +inf ou -inf) -- e prova que cada funcao que
 * le valores ou timestamps o REPROVA, em vez de aceita-lo como "sem violacao"
 * (comportamento anterior: `v < min` e `v >= max` sao ambas falsas para NaN).
 *
 * Os parametros (limites, T_max) continuam finitos -- sao configuracao confiavel.
 * Junto com `--nan-check` (ligada em todas as execucoes do rodar_verificacao.sh),
 * isto fecha a lacuna: as provas simbolicas cobrem valores finitos e este harness
 * cobre os nao finitos.
 *
 * PROPRIEDADES PROVADAS:
 *   1. nao_finito(x) e verdadeiro exatamente para NaN/+-inf e falso para finitos.
 *   2. check_janela_na_fase e check_perda_maxima: valor nao finito => violado, no
 *      proprio registro avaliado (indice 0).
 *   3. check_phi4_duracao_fases: t_in ou t_out nao finito (o sentinela -1.0 e
 *      finito) => violado.
 *   4. check_phi5_duracao_ciclo: t_in de P20 ou do fim nao finito, ou ultimo
 *      t_out nao finito quando o fim nunca ocorre => violado.
 */

#include "monitor_core.h"

int nondet_int(void);
double nondet_double(void);

/* Predicado INDEPENDENTE de nao_finito() (a funcao sob prova): se as premissas do harness
 * usassem a propria funcao, um defeito nela (ex. nao reconhecer NaN) excluiria os casos
 * ruins das premissas e a prova passaria vazia. */
#define NF(x) ((x) != (x) || (x) > DBL_MAX_C || (x) < -DBL_MAX_C)

int main(void)
{
    int idx = nondet_int();
    int caso = nondet_int();
    double minimo = nondet_double();
    double maximo = nondet_double();
    double limite = nondet_double();
    double tmax = nondet_double();
    double x = nondet_double();
    double fin = nondet_double();
    double v = nondet_double();
    int states[2];
    double valor[1];
    double t_in[2];
    double t_out[2];
    double t_max_por_fase[1];
    CheckResult res;

    __ESBMC_assume(idx >= 0 && idx < NUM_PHASES);
    __ESBMC_assume(!NF(minimo) && !NF(maximo) && !NF(limite));
    __ESBMC_assume(!NF(tmax));
    __ESBMC_assume(!NF(fin));
    __ESBMC_assume(NF(v));                   /* o DADO: NaN, +inf ou -inf */

    /* 1) o predicado e exato */
    __ESBMC_assert(nao_finito(v) == 1, "nao_finito: NaN/+-inf => 1");
    __ESBMC_assume(!NF(x));
    __ESBMC_assert(nao_finito(x) == 0, "nao_finito: valor finito => 0");

    /* 2) janela e perda */
    states[0] = idx;
    valor[0] = v;
    res = check_janela_na_fase(1, states, valor, idx, minimo, maximo);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_janela_na_fase: violado e exatamente 0 ou 1 (contrato de CheckResult)");
    __ESBMC_assert(res.violado == 1 && res.indice_fase == 0,
                    "janela: valor nao finito (NaN/+-inf) e VIOLACAO no proprio registro");
    res = check_perda_maxima(1, states, valor, idx, limite);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_perda_maxima: violado e exatamente 0 ou 1 (contrato de CheckResult)");
    __ESBMC_assert(res.violado == 1 && res.indice_fase == 0,
                    "perda: valor nao finito (NaN/+-inf) e VIOLACAO no proprio registro");

    /* 3) phi4: um passo; timestamp de entrada OU de saida nao finito */
    __ESBMC_assume(caso >= 0 && caso <= 1);
    states[0] = 0;
    t_max_por_fase[0] = tmax;
    if (caso == 0) {            /* t_in nao finito */
        t_in[0] = v;
        t_out[0] = fin;         /* saida finita (ou o sentinela -1.0, que tambem e finito) */
    } else {                    /* t_out nao finito */
        t_in[0] = fin;
        t_out[0] = v;
    }
    res = check_phi4_duracao_fases(1, states, t_in, t_out, t_max_por_fase, 1);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi4_duracao_fases: violado e exatamente 0 ou 1 (contrato de CheckResult)");
    __ESBMC_assert(res.violado == 1 && res.indice_fase == 0,
                    "phi4: timestamp nao finito e VIOLACAO");

    /* 4) phi5: P20 -> fim */
    states[0] = IDX_P20;
    states[1] = IDX_PROCESS_END;
    t_out[0] = TIMESTAMP_INEXISTENTE;
    t_out[1] = TIMESTAMP_INEXISTENTE;
    if (caso == 0) {            /* entrada de P20 nao finita */
        t_in[0] = v;
        t_in[1] = fin;
    } else {                    /* entrada do fim nao finita */
        t_in[0] = fin;
        t_in[1] = v;
    }
    __ESBMC_assume(tmax > 0.0);
    res = check_phi5_duracao_ciclo(2, states, t_in, t_out, IDX_P20, IDX_PROCESS_END, tmax);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi5_duracao_ciclo: violado e exatamente 0 ou 1 (contrato de CheckResult)");
    __ESBMC_assert(res.violado == 1, "phi5: timestamp de inicio ou de fim nao finito e VIOLACAO");

    /* phi5, caso (b): o fim nunca ocorre e o ultimo t_out nao e finito */
    t_in[0] = fin;
    t_out[0] = v;
    res = check_phi5_duracao_ciclo(1, states, t_in, t_out, IDX_P20, IDX_PROCESS_END, tmax);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi5_duracao_ciclo: violado e exatamente 0 ou 1 (contrato de CheckResult)");
    __ESBMC_assert(res.violado == 1, "phi5: fim ausente com ultimo t_out nao finito e VIOLACAO");

    return 0;
}
