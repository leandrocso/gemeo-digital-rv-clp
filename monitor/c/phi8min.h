/*
 * phi8min.h -- permanencia MINIMA por passo (phi8min), reforco (b), 20/12/2026. Camada NOVA ao lado do nucleo:
 * monitor_core.c NAO muda (as provas da suite continuam valendo). Espelho Python: analisa_e2_phi8min.py (regra R3 da
 * linha de base estilo Alla & Mocanu, fixada antes de rodar).
 *
 *   phi8min = G( sai_nominal_pelo_temporizador(p) -> d(p) >= T_min(p) ),  T_min(p) = T(p) / 1,2 - delta (delta = 1 s)
 *
 * A GUARDA (passo sai pelo fim do temporizador, ativo na receita, saida pela aresta nominal, sem codigo de falha, nao e o
 * aborto em P40) e calculada FORA, pelo chamador, a partir das trocas de passo, e chega aqui em aplica[i] (0/1), como as
 * guardas de guarda.c. Contrato de retorno = CheckResult do nucleo:
 *   - estado fora de [0, num_estados) -> (1, i, 0, 0)  (divergencia de modelo, como phi8)
 *   - aplica[i] = 1 e t_in/t_out/limite nao finito -> (1, i, 0, limite)   (fail-safe, como o nucleo)
 *   - aplica[i] = 1, o passo saiu (t_out != TIMESTAMP_INEXISTENTE) e t_out - t_in < t_min[s] -> (1, i, dur, t_min[s])
 *   - passo aberto (t_out == TIMESTAMP_INEXISTENTE) ou aplica[i] = 0: nada a avaliar nesse registro
 *   - senao (0, -1, 0, 0). Reporta a PRIMEIRA violacao.
 */
#ifndef PHI8MIN_H
#define PHI8MIN_H
#include "monitor_core.h"
CheckResult check_phi8min_duracao(int n, const int *states, const double *t_in, const double *t_out,
                                  const double *t_min_por_fase, const int *aplica, int num_estados);
#endif
