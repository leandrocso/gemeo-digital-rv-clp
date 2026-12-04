/*
 * diferencial.c -- TESTE DIFERENCIAL: roda o nucleo em C (monitor_core.c)
 * contra uma amostra de casos REAIS da receita 13 "Recipe A" (~19.000 ciclos,
 * ver gerar_amostra.py) e confere, para CADA caso, se o resultado bate com o
 * ja calculado pela versao Python VALIDADA (monitor_core.py + a logica de
 * validar_dados_reais.py).
 *
 * Cobre check_transicoes_validas (phi6 ONLINE, com traces de passos gerados -- ver
 * gerar_amostra.py), check_janela_na_fase, check_perda_maxima (perda_P30/perda_P60),
 * check_falha_nao_reportada (phi2) e
 * check_phi5_duracao_ciclo -- as quatro funcoes do nucleo que sao de fato
 * avaliadas contra dado real. check_phi4_duracao_fases e
 * check_phi6_sequencia_ativa NAO entram aqui: tab_resultados nao tem
 * timestamp por fase, entao nao ha "resultado real esperado" para
 * diferenciar contra (ver README/monitor_core.h) -- essas duas so sao
 * verificadas simbolicamente (harness_phi4_soundness.c/harness_phi4_completude.c, harness_phi6.c).
 *
 * COMO RODAR: nao ha compilador C neste ambiente (sem gcc/clang/WSL) -- o
 * proprio ESBMC e usado como executor, ja que os dados aqui sao 100%
 * CONCRETOS (nada de nondet_*): o ESBMC symbolic-executa o caminho concreto
 * e os assert()s de equivalencia funcionam como oraculo de teste. Se todos
 * passarem, ESBMC reporta "VERIFICATION SUCCESSFUL".
 *
 *     esbmc diferencial.c --overflow-check --unwind <N_max+1> --multi-property
 *
 * (--unwind precisa cobrir o maior loop `for` abaixo, que tem tamanho
 * JANELA_N/FALHA_N/PHI5_N -- ver rodar_verificacao.sh para o valor exato usado.)
 */

#include "monitor_core.h"
#include "amostra_janela.h"
#include "amostra_perda.h"
#include "amostra_falha.h"
#include "amostra_transicoes.h"
#include "amostra_phi5.h"

int main(void)
{
    int i;

    /* ---- check_janela_na_fase (phi1/phi3/janela_P20/janela_P90) ---- */
    for (i = 0; i < JANELA_N; i++) {
        int states[1];
        double valor[1];
        CheckResult res;
        states[0] = 0;
        valor[0] = janela[i].v;
        res = check_janela_na_fase(1, states, valor, 0, janela[i].minimo, janela[i].maximo);
        __ESBMC_assert(res.violado == janela[i].esp_violado, "janela: violado bate com o Python");
        __ESBMC_assert(res.indice_fase == janela[i].esp_indice, "janela: indice_fase bate com o Python");
        __ESBMC_assert(res.valor_observado == janela[i].esp_valor, "janela: valor_observado bate com o Python");
        __ESBMC_assert(res.limite == janela[i].esp_limite, "janela: limite bate com o Python");
    }

    /* ---- check_perda_maxima (perda_P30/perda_P60) ---- */
    for (i = 0; i < PERDA_N; i++) {
        int states[1];
        double valor[1];
        CheckResult res;
        states[0] = 0;
        valor[0] = perda[i].v;
        res = check_perda_maxima(1, states, valor, 0, perda[i].limite_perda);
        __ESBMC_assert(res.violado == perda[i].esp_violado, "perda: violado bate com o Python");
        __ESBMC_assert(res.indice_fase == perda[i].esp_indice, "perda: indice_fase bate com o Python");
        __ESBMC_assert(res.valor_observado == perda[i].esp_valor, "perda: valor_observado bate com o Python");
        __ESBMC_assert(res.limite == perda[i].esp_limite, "perda: limite bate com o Python");
    }

    /* ---- check_transicoes_validas (phi6 ONLINE) ---- */
    for (i = 0; i < TRANS_N; i++) {
        CheckResult res;
        if (trans[i].circ == 0) {
            res = check_transicoes_validas(trans[i].n, trans[i].states, edges_frontal_from,
                                            edges_frontal_to, EDGES_FRONTAL_N, trans[i].inicial);
        } else {
            res = check_transicoes_validas(trans[i].n, trans[i].states, edges_traseira_from,
                                            edges_traseira_to, EDGES_TRASEIRA_N, trans[i].inicial);
        }
        __ESBMC_assert(res.violado == trans[i].esp_violado, "transicoes: violado bate com o Python");
        __ESBMC_assert(res.indice_fase == trans[i].esp_indice, "transicoes: indice bate com o Python");
        __ESBMC_assert(res.valor_observado == trans[i].esp_valor, "transicoes: valor_observado bate com o Python");
        __ESBMC_assert(res.limite == trans[i].esp_limite, "transicoes: limite bate com o Python");
    }

    /* ---- check_falha_nao_reportada (phi2) ---- */
    for (i = 0; i < FALHA_N; i++) {
        CheckResult res = check_falha_nao_reportada(falha[i].id_falha, falha[i].codigo_proibido);
        __ESBMC_assert(res.violado == falha[i].esp_violado, "phi2: violado bate com o Python");
        __ESBMC_assert(res.indice_fase == falha[i].esp_indice, "phi2: indice_fase bate com o Python");
        __ESBMC_assert(res.valor_observado == falha[i].esp_valor, "phi2: valor_observado bate com o Python");
        __ESBMC_assert(res.limite == falha[i].esp_limite, "phi2: limite bate com o Python");
    }

    /* ---- check_phi5_duracao_ciclo (via trace sintetico de 2 pontos que ---- *
     * reproduz TEMPOTESTE x T_ciclo_max -- ver gerar_amostra.py)             */
    for (i = 0; i < PHI5_N; i++) {
        int states[2];
        double t_in[2];
        double t_out[2];
        CheckResult res;
        states[0] = IDX_P20;
        states[1] = IDX_PROCESS_END;
        t_in[0] = 0.0;
        t_in[1] = phi5[i].tempoteste;
        t_out[0] = TIMESTAMP_INEXISTENTE;
        t_out[1] = TIMESTAMP_INEXISTENTE;
        res = check_phi5_duracao_ciclo(2, states, t_in, t_out, IDX_P20, IDX_PROCESS_END, phi5[i].t_ciclo_max);
        __ESBMC_assert(res.violado == phi5[i].esp_violado, "phi5: violado bate com o Python");
        __ESBMC_assert(res.indice_fase == phi5[i].esp_indice, "phi5: indice_fase bate com o Python");
        __ESBMC_assert(res.valor_observado == phi5[i].esp_valor, "phi5: valor_observado bate com o Python");
        __ESBMC_assert(res.limite == phi5[i].esp_limite, "phi5: limite bate com o Python");
    }

    return 0;
}
