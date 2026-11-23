/*
 * veredito_b4.h -- Veredito de QUATRO valores (B4) para o monitor, durante um ciclo em andamento (Fase 2).
 *
 * Camada NOVA sobre o nucleo: nao altera monitor_core.c/.h (as 528 propriedades da suite v19 continuam valendo);
 * as funcoes b4_* CHAMAM as funcoes check_* existentes e so interpretam o resultado. Espelho em Python: veredito.py.
 *
 * Valores (ordem de verdade: VIOL_DEF < VIOL_PRES < OK_PRES < OK_DEF, entao a conjuncao de condicoes e o MINIMO):
 *   B4_OK_DEF    (T)   satisfeito e nao pode mais ser violado neste ciclo
 *   B4_OK_PRES   (Tp)  ate agora ok; continuaria ok se o estado atual se repetisse (stuttering)
 *   B4_VIOL_PRES (Fp)  ainda nao violado de forma definitiva, mas se o estado atual se repetir sera violado
 *                      (ha uma resposta devida e o prazo correria)
 *   B4_VIOL_DEF  (F)   violacao definitiva (bad prefix): nenhuma continuacao do traco desfaz
 *
 * Regras por classe (ver propriedades.py):
 *   safety              violacao -> VIOL_DEF; sem violacao e ciclo em andamento -> OK_PRES; ciclo terminou (done) -> OK_DEF
 *   guarded_safety      igual, mas com a guarda falsa e ciclo em andamento o veredito ANTERIOR e mantido
 *   resposta_com_prazo  prazo estourado -> VIOL_DEF; resposta devida dentro do prazo -> VIOL_PRES; ciclo terminou -> OK_DEF
 * Irrevogabilidade: com `anterior` definitivo (OK_DEF ou VIOL_DEF), o resultado e sempre o proprio `anterior`.
 *
 * `done` = o ciclo chegou ao seu fim normal (nao e parada do operador). Ciclo interrompido tem done = 0 e pode
 * terminar em OK_PRES / VIOL_PRES.
 */
#ifndef VEREDITO_B4_H
#define VEREDITO_B4_H

#include "monitor_core.h"

#define B4_VIOL_DEF   0
#define B4_VIOL_PRES  1
#define B4_OK_PRES    2
#define B4_OK_DEF     3

/* "Sem prazo" no vetor t_max_por_fase (passos sem temporizador no CLP; = plc_model.LIMITE_SEM_PRAZO). */
#define B4_LIMITE_SEM_PRAZO 1.0e9

/* 1 se v e OK_DEF ou VIOL_DEF. */
int b4_definitivo(int v);

/* Conjuncao de duas condicoes = minimo na ordem de verdade. */
int b4_conjuncao(int a, int b);

/* Combinadores por classe (entrada: se o `check_*` antigo acusou violacao, e os sinalizadores do ciclo). */
int b4_safety(int violado, int done, int anterior);
int b4_guarded(int violado, int guarda, int done, int anterior);
int b4_resposta(int violado, int resposta_devida, int done, int anterior);

/* Versoes sobre o traco: chamam o check_* antigo correspondente. */
int b4_janela(int n, const int *states, const double *valor, int idx_fase, double minimo, double maximo,
              int done, int anterior);                                  /* guarded_safety: phi1/3/5/6 */
int b4_perda(int n, const int *states, const double *valor, int idx_fase, double limite,
             int done, int anterior);                                   /* guarded_safety: phi2/4 */
int b4_phi7(int id_falha_ciclo, int codigo_falha_proibido, int done, int anterior);   /* safety */
/* phi8: `ultimo_aberto` = o ultimo registro e o passo corrente, ainda aberto (o chamador passa t_out = agora nele). */
int b4_phi8(int n, const int *states, const double *t_in, const double *t_out, const double *t_max_por_fase,
            int num_estados, int ultimo_aberto, int done, int anterior);              /* resposta_com_prazo */
/* phi9: sem o fim do ciclo no traco, o ciclo esta PENDENTE (VIOL_PRES) ate o tempo decorrido passar de t_ciclo_max. */
int b4_phi9(int n, const int *states, const double *t_in, const double *t_out, int idx_fase_inicio,
            int idx_fase_fim, double t_ciclo_max, int done, int anterior);            /* resposta_com_prazo */
int b4_phi10(int n, const int *states, const int *edge_from, const int *edge_to, int num_edges, int inicial,
             int done, int anterior);                                   /* guarded_safety: relacao de transicao */

#endif /* VEREDITO_B4_H */
