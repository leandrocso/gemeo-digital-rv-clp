/*
 * harness_phi4_soundness.c -- prova SIMBOLICA de check_phi4_duracao_fases,
 * METADE 1/2: SEGURANCA + SOUNDNESS.
 *
 * (O harness_phi4.c original foi dividido em dois porque a versao unica,
 * com os asserts de completude em laco sobre as MAX_N posicoes, nao
 * terminou em 43 min -- ver harness_phi4_completude.c para a outra metade.
 * As duas metades juntas provam o MESMO conjunto de propriedades.)
 *
 * LIMITACAO DOCUMENTADA (aceita, nao mais em investigacao -- ver README e
 * validar_dados_reais.py): phi4 e validavel SOMENTE em cenario sintetico.
 * tab_resultados nao grava timestamp de entrada/saida por fase, so o
 * TEMPOTESTE agregado do ciclo inteiro -- entao nao ha "resultado real" para
 * um teste diferencial (ver diferencial.c, que por isso NAO inclui phi4).
 * Este harness prova a funcao apenas SIMBOLICAMENTE, com faixas informadas
 * pela config SINTETICA (config_receita13.json: T_i_max por fase vai de
 * 3,6s a 72s nesta receita; usamos uma faixa mais generosa abaixo para a
 * prova continuar valendo se a receita mudar).
 *
 * PROPRIEDADE DE SEGURANCA MAIS IMPORTANTE AQUI: `states[i]` chega da
 * ENTRADA (trace observado) e por isso e tratado como NAO CONFIAVEL --
 * deixamos ele TOTALMENTE livre (nao restrito a [0, num_estados)) para provar
 * que a guarda de limites dentro da propria funcao (`if (s < 0 || s >=
 * num_estados)`) e suficiente para nunca indexar t_max_por_fase fora dos
 * limites, mesmo com um indice de fase corrompido/invalido no trace.
 *
 * Propriedades desta metade (soundness): "violado" implica violacao real,
 * o indice reportado e valido, e o valor_observado e a duracao real.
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

    __ESBMC_assert(res.indice_fase == -1 || (res.indice_fase >= 0 && res.indice_fase < n),
                    "phi4: indice_fase e -1 ou um indice valido do trace");

    __ESBMC_assert((res.violado == 1) == (res.indice_fase >= 0),
                    "phi4: violacao sempre aponta uma posicao do trace; 'OK' sempre devolve -1");

    if (res.indice_fase >= 0) {
        int s = states[res.indice_fase];
        if (s < 0 || s >= num_estados) {
            __ESBMC_assert(res.violado == 1,
                            "phi4: fase com indice invalido no trace e sempre violacao (divergencia de modelo)");
        } else if (t_out[res.indice_fase] == TIMESTAMP_INEXISTENTE) {
            __ESBMC_assert(res.valor_observado == TIMESTAMP_INEXISTENTE,
                            "phi4: fase sem saida e reportada como 'nunca saiu' (caso b)");
        } else {
            __ESBMC_assert(res.valor_observado == t_out[res.indice_fase] - t_in[res.indice_fase],
                            "phi4: valor_observado e a duracao REAL da fase violada");
            __ESBMC_assert(res.valor_observado > t_max_por_fase[s],
                            "phi4: 'violado por duracao' implica duracao REALMENTE acima do limite");
        }
    }

    return 0;
}
