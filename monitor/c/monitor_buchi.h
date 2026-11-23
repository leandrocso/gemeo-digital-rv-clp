/*
 * monitor_buchi.h -- Monitor SEQUENCIAL (sem pthreads) da propriedade de liveness da Fase 6:
 *
 *     phi = G( INICIO -> F( FIM || ALARME ) )        negacao: F( ini && G( !fim && !alm ) )
 *
 * Mesmo padrao do Listing 1 do artigo (Morse et al., SoSyM 2013) -- automato de Buchi da negacao + veredito de 4 valores --,
 * mas o monitor NAO e uma thread: o chamador (o modelo do CLP) chama monitor_passo() logo depois de cada troca de passo.
 * As tabelas (c/buchi_tabelas.h) sao pre-calculadas por gerar_liveness_clp.py; aqui so ha consulta (sem laco), o que mantem a
 * prova do ESBMC pequena.
 *
 * Veredito no fim do traco (valores de c/veredito_b4.h, mesma ordem: VIOL_DEF < VIOL_PRES < OK_PRES < OK_DEF):
 *   BUCHI_VAZIO[S]      => OK_DEF    (bad prefix de !phi: nenhuma continuacao viola phi)        -- nunca ocorre para este phi
 *   BUCHI_UNIVERSAL[S]  => VIOL_DEF  (good prefix de !phi: toda continuacao viola phi)          -- nunca ocorre para este phi
 *   BUCHI_STUTTER[S][ultima letra] => VIOL_PRES (se o estado atual se repetir para sempre, phi e violada)
 *   senao                          => OK_PRES
 * Vivacidade pura nao tem bad prefix nem good prefix: o veredito OSCILA entre OK_PRES e VIOL_PRES (secao 5.3 do artigo).
 */
#ifndef MONITOR_BUCHI_H
#define MONITOR_BUCHI_H

#include "veredito_b4.h"

typedef struct {
    int S;       /* macroestado: bit0 = q0 (esperando), bit1 = q1 (ciclo aberto, aceitador) */
    int ultima;  /* ultima letra observada: ini | fim<<1 | alm<<2 */
} MonitorBuchi;

void mb_init(MonitorBuchi *m);
/* Chamar logo apos cada troca de passo (e uma vez no estado inicial). ini = passo e INICIO; fim = passo e FIM; alm = alarme ativo. */
void monitor_passo(MonitorBuchi *m, int ini, int fim, int alm);
/* B4_OK_DEF / B4_OK_PRES / B4_VIOL_PRES / B4_VIOL_DEF para o traco observado ate agora. */
int monitor_veredito(const MonitorBuchi *m);

#endif /* MONITOR_BUCHI_H */
