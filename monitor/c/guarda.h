/*
 * guarda.h -- GUARDA EXPLICITA das condicoes "guarded safety" (Fase 3, v20).
 *
 * Camada NOVA sobre monitor_core.c: nao altera nenhuma funcao do nucleo; as funcoes *_guardado CHAMAM as check_* antigas
 * e so decidem QUANDO a obrigacao existe. Espelho exato de guarda.py. Provas em harness_guarda.c.
 *
 * Paralelo com a Fig. 4 de Morse et al. (SoSyM 2013): la a flag `looking` liga a checagem so no trecho em que ela faz
 * sentido (G(looking -> psi)); aqui a guarda liga o prazo de um passo so quando ha prazo e a troca de passo ja foi
 * publicada ao PC (G(guarda -> sai(p) dentro do prazo)).
 *
 * A guarda de cada condicao:
 *   phi8 (prazo por passo)   guarda_ativa(limite, tempo_no_passo, atraso):
 *                              0 se o passo NAO tem prazo (limite finito >= GUARDA_SEM_PRAZO: STANDBY, TRANSIT, P0, P10, P15, P42)
 *                              0 durante a janela de publicacao (tempo no passo < atraso; 1 s no CLP, TMR_DV_PASSO_DELAY)
 *   phi9 (prazo do ciclo)    guarda_phi9: o relogio so existe depois de ent(P20)  (STANDBY/TRANSIT ficam de fora do trecho)
 *   janela e perda           guarda_fase_presente: so obriga quando o traco passa pela fase da condicao (at(p))
 * Em todas, guarda == 0 -> a condicao nao acusa violacao; guarda == 1 -> resultado IGUAL ao da condicao sem guarda.
 *
 * Sobre a janela de publicacao: o atraso de 1 s ja esta SOMADO ao prazo no vetor t_max (t x margem + atraso, plc_model.py),
 * entao um passo dentro da janela nunca estoura o prazo (precondicao: limite >= atraso). A janela explicita nao muda
 * nenhum resultado; ela documenta de onde vem o +1 s e a prova mostra que ele e coerente com a guarda.
 */
#ifndef GUARDA_H
#define GUARDA_H

#include "monitor_core.h"

/* "sem prazo" no vetor t_max do nucleo (= plc_model.LIMITE_SEM_PRAZO = B4_LIMITE_SEM_PRAZO). */
#define GUARDA_SEM_PRAZO 1.0e9

/* 1 se o passo tem prazo; 0 se o limite e finito e >= GUARDA_SEM_PRAZO. Limite NaN/infinito -> 1 (o nucleo reprova). */
int guarda_prazo(double limite);

/* 0 dentro da janela de publicacao (atraso > 0 e tempo no passo < atraso); 1 caso contrario (inclui tempo NaN). */
int guarda_publicacao(double t_no_passo, double atraso);

/* guarda_prazo AND guarda_publicacao. */
int guarda_ativa(double limite, double t_no_passo, double atraso);

/* 1 se a posicao i de phi8 (estado s, t_in, t_out) NAO gera obrigacao: entrada "normal" (estado valido, tempos e limite
 * finitos, t_out != TIMESTAMP_INEXISTENTE) E guarda_ativa == 0. Entrada anormal nunca e dispensada (o nucleo continua
 * acusando NaN/infinito, estado invalido e "passo que nunca saiu"). */
int guarda_phi8_dispensa(int s, double t_in, double t_out, const double *t_max_por_fase, int num_estados, double atraso);

/* phi8 como G(guarda -> check): mesmos argumentos de check_phi4_duracao_fases + atraso de publicacao (s). */
CheckResult check_phi8_guardado(int n, const int *states, const double *t_in, const double *t_out,
                                const double *t_max_por_fase, int num_estados, double atraso);

/* 1 se o traco contem idx_fase_inicio (ent(P20)). */
int guarda_phi9(int n, const int *states, int idx_fase_inicio);

/* phi9 como G(ent(P20) -> check_phi5_duracao_ciclo). Guarda 0 -> (0, -1, 0.0, t_ciclo_max), como o nucleo ("nao avaliavel"). */
CheckResult check_phi9_guardado(int n, const int *states, const double *t_in, const double *t_out,
                                int idx_fase_inicio, int idx_fase_fim, double t_ciclo_max);

/* 1 se alguma posicao do traco esta na fase idx_fase (at(p)). */
int guarda_fase_presente(int n, const int *states, int idx_fase);

/* janela/perda como G(at(p) -> check). Guarda 0 -> (0, -1, 0.0, maximo|limite), como o nucleo (fase ausente). */
CheckResult check_janela_guardada(int n, const int *states, const double *valor, int idx_fase, double minimo, double maximo);
CheckResult check_perda_guardada(int n, const int *states, const double *valor, int idx_fase, double limite);

#endif /* GUARDA_H */
