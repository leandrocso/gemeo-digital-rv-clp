/*
 * harness_phi6.c -- prova SIMBOLICA de check_phi6_sequencia_ativa.
 *
 * LIMITACAO DOCUMENTADA (aceita -- ver README): phi6 nao e validavel contra
 * dado real (tab_resultados nao tem timestamp por fase; uma aproximacao via
 * VALORES foi tentada e REJEITADA por regressao -- ver validar_dados_reais.py).
 * Por isso, como phi4, phi6 so e verificada SIMBOLICAMENTE aqui, sem
 * diferencial contra dado real.
 *
 * `states` (o trace observado) fica TOTALMENTE livre -- inclusive fora de
 * 0..NUM_PHASES-1 -- para provar que a comparacao index-a-index nao acessa
 * fora dos limites nem em caso de dado de entrada corrompido. `active_sequence`
 * (a sequencia esperada, vinda da receita/config -- fonte confiavel) fica
 * restrita a indices de fase validos.
 *
 * Prova soundness (marcadores e posicao reportada sao reais) e COMPLETUDE:
 * "OK" implica trace identico a sequencia ativa, e uma divergencia
 * reportada na posicao i implica que as posicoes 0..i-1 estavam conformes.
 */

#include "monitor_core.h"

#define MAX_N 12

int nondet_int(void);

int main(void)
{
    int n = nondet_int();
    int num_active = nondet_int();
    int states[MAX_N];
    int active_sequence[MAX_N];
    int i;
    CheckResult res;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(num_active >= 0 && num_active <= MAX_N);

    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();  /* de proposito sem assume -- ver comentario acima */
        active_sequence[i] = nondet_int();
        __ESBMC_assume(active_sequence[i] >= 0 && active_sequence[i] < NUM_PHASES);
    }

    res = check_phi6_sequencia_ativa(n, states, active_sequence, num_active);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_phi6_sequencia_ativa: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    __ESBMC_assert(
        res.indice_fase == -1 || res.indice_fase == -2 || res.indice_fase == -3 ||
        (res.indice_fase >= 0 && res.indice_fase < n && res.indice_fase < num_active),
        "phi6: indice_fase e um marcador valido (-1/-2/-3) ou uma posicao dentro dos DOIS vetores"
    );

    if (res.violado == 0) {
        __ESBMC_assert(n == num_active,
                        "phi6: 'nao violado' implica trace e sequencia ativa com o MESMO tamanho");
    }
    if (res.indice_fase == -2) {
        __ESBMC_assert(n < num_active, "phi6: marcador -2 (trace curto) implica REALMENTE n < num_active");
    }
    if (res.indice_fase == -3) {
        __ESBMC_assert(n > num_active, "phi6: marcador -3 (trace longo) implica REALMENTE n > num_active");
    }
    if (res.indice_fase >= 0) {
        __ESBMC_assert(states[res.indice_fase] != active_sequence[res.indice_fase],
                        "phi6: posicao de divergencia reportada REALMENTE diverge");
    }
    __ESBMC_assert(res.violado == (res.indice_fase != -1),
                    "phi6: -1 so e devolvido quando nao ha violacao");

    /* COMPLETUDE: todas as posicoes ANTES da divergencia reportada (ou o
     * prefixo comum inteiro, nos casos OK/-2/-3) batem com a sequencia ativa
     * -- a funcao reporta a PRIMEIRA divergencia e nunca declara "OK" para
     * um trace que diverge em alguma posicao. */
    for (i = 0; i < MAX_N; i++) {
        int m = (n < num_active) ? n : num_active;
        int ate = (res.indice_fase >= 0) ? res.indice_fase : m;
        if (i < ate) {
            __ESBMC_assert(states[i] == active_sequence[i],
                            "phi6: posicoes nao reportadas REALMENTE seguem a sequencia ativa");
        }
    }

    return 0;
}
