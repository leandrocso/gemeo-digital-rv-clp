/*
 * harness_b4_diferencial.c -- teste DIFERENCIAL Python x C do veredito B4 (Fase 2). Os casos e os vereditos esperados vem de
 * amostra_b4.h (gerado por gerar_amostra_b4.py a partir de veredito.py); aqui o C (veredito_b4.c, que chama o nucleo)
 * tem de devolver exatamente o mesmo. Entradas 100% concretas (como diferencial.c); o ESBMC e o executor.
 *   -DKIND=0  combinadores b4_safety / b4_guarded / b4_resposta em TODAS as combinacoes;
 *   -DKIND=n  casos de traco da condicao n: 1 janela, 2 perda, 3 phi7, 4 phi8, 5 phi9, 6 phi10 (inclui estado fora da faixa,
 *             passo que nao saiu, passo aberto, valores na fronteira e `anterior` definitivo).
 * Uma condicao por compilacao, percorrendo so a faixa de casos dela (o harness unico com todos os casos passou de 300 s).
 */

#include "veredito_b4.h"
#include "amostra_b4.h"

#ifndef KIND
#define KIND 0
#endif
#define PASTE2(a, b) a##b
#define PASTE(a, b) PASTE2(a, b)

int main(void)
{
    int i;
#if KIND == 0
    for (i = 0; i < B4_N_COMB; i++) {
        int tipo = B4_COMB[i][0];
        int got;
        if (tipo == 0) {
            got = b4_safety(B4_COMB[i][1], B4_COMB[i][3], B4_COMB[i][4]);
        } else if (tipo == 1) {
            got = b4_guarded(B4_COMB[i][1], B4_COMB[i][2], B4_COMB[i][3], B4_COMB[i][4]);
        } else {
            got = b4_resposta(B4_COMB[i][1], B4_COMB[i][2], B4_COMB[i][3], B4_COMB[i][4]);
        }
        __ESBMC_assert(got == B4_COMB[i][5], "B4 diferencial: combinador C igual ao Python");
    }
#else
    for (i = PASTE(B4_INI_, KIND); i < PASTE(B4_FIM_, KIND); i++) {      /* so os casos desta condicao */
        const CasoB4 *c = &B4_TRACOS[i];
        int got = 0;
#if KIND == 1
        got = b4_janela(c->n, c->states, c->valor, c->idx, c->a, c->b, c->done, c->anterior);
#elif KIND == 2
        got = b4_perda(c->n, c->states, c->valor, c->idx, c->a, c->done, c->anterior);
#elif KIND == 3
        got = b4_phi7(c->idx, c->fim, c->done, c->anterior);
#elif KIND == 4
        got = b4_phi8(c->n, c->states, c->t_in, c->t_out, c->tmax, c->num_estados, c->aberto, c->done, c->anterior);
#elif KIND == 5
        got = b4_phi9(c->n, c->states, c->t_in, c->t_out, c->idx, c->fim, c->a, c->done, c->anterior);
#else
        got = b4_phi10(c->n, c->states, c->ef, c->et, c->ne, c->inicial, c->done, c->anterior);
#endif
        __ESBMC_assert(got == c->esperado, "B4 diferencial: veredito sobre o traco em C igual ao do Python");
    }
#endif
    return 0;
}
