/* clp_grafo.h -- GERADO por gerar_liveness_clp.py a partir de plc_model.py + config_receita13.json. NAO EDITAR.
 * Modelo do CLP (circuito frontal A0) para a Fase 6: 22 passos, tipo de cada um, timers em scans e as arestas do grafo.
 * 1 scan = 5 s de tempo real (abstracao de tempo, decisao nossa). Premissa F1: liberacao do vacuo em P42 chega em ate 3 scans (o CLP nao limita P42). */
#ifndef CLP_GRAFO_H
#define CLP_GRAFO_H

#define NPASSOS 22
#define CLP_W_P42 3
#define CLP_TCAP 255

/* indice denso de cada passo (igual a plc_model.IDX) */
#define I_P0 0
#define I_P10 1
#define I_P15 2
#define I_P20 3
#define I_P30 4
#define I_P40 5
#define I_P42 6
#define I_P50 7
#define I_P60 8
#define I_P70 9
#define I_P72 10
#define I_P80 11
#define I_P85 12
#define I_P90 13
#define I_P100 14
#define I_P105 15
#define I_P106 16
#define I_P110 17
#define I_P120 18
#define I_P130 19
#define I_P132 20
#define I_P135 21

/* tipos: 0 espera sem timer, 1 timer fixo, 2 teste cronometrado, 3 condicao com timeout, 4 nunca ativado */
static const int CLP_PASSO[NPASSOS] = {0, 10, 15, 20, 30, 40, 42, 50, 60, 70, 72, 80, 85, 90, 100, 105, 106, 110, 120, 130, 132, 135};
static const int CLP_TIPO[NPASSOS]  = {0, 0, 0, 2, 2, 2, 0, 2, 2, 2, 1, 3, 2, 2, 1, 4, 4, 1, 5, 1, 4, 1};
/* T em scans (0 = sem timer). Passo com timer sai no scan em que 'scans no passo' chega a T */
static const int CLP_T[NPASSOS]     = {0, 0, 0, 2, 1, 1, 0, 12, 1, 1, 2, 9, 1, 1, 2, 0, 0, 1, 1, 3, 0, 1};

#define CLP_NARESTAS 33
/* arestas do circuito frontal: nominais (tipo 0) e de desvio (tipo 1) -- plc_model.ARESTAS_NOMINAIS / ARESTAS_DESVIO */
static const int CLP_DE[CLP_NARESTAS]   = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 19, 21, 0, 0, 2, 3, 7, 8, 9, 14, 5, 5, 6, 10, 11, 12, 18};
static const int CLP_PARA[CLP_NARESTAS] = {2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 19, 21, 1, 1, 17, 1, 5, 5, 5, 5, 5, 14, 17, 14, 14, 14, 14, 2};
static const int CLP_ATIPO[CLP_NARESTAS] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
/* T de cada passo com timer, como constante (o ESBMC resolve bem constantes; indexar um vetor com o passo simbolico vira
 * teoria de arrays e a prova fica lenta -- ver docs/liveness_clp.md, secao de desempenho) */
#define T_P20 2
#define T_P30 1
#define T_P40 1
#define T_P50 12
#define T_P60 1
#define T_P70 1
#define T_P72 2
#define T_P80 9
#define T_P85 1
#define T_P90 1
#define T_P100 2
#define T_P110 1
#define T_P120 1
#define T_P130 3
#define T_P135 1

/* aresta (p -> novo) existe? Mascara de destinos por passo de origem, consultada sem vetor: bit `novo` da mascara de `p` */
static int clp_adj(int p, int novo)
{
    unsigned int m = 0u;
    switch (p) {
    case I_P0: m = 0x020002u; break;
    case I_P10: m = 0x000004u; break;
    case I_P15: m = 0x00000au; break;
    case I_P20: m = 0x000030u; break;
    case I_P30: m = 0x000020u; break;
    case I_P40: m = 0x024040u; break;
    case I_P42: m = 0x004080u; break;
    case I_P50: m = 0x000120u; break;
    case I_P60: m = 0x000220u; break;
    case I_P70: m = 0x000420u; break;
    case I_P72: m = 0x004800u; break;
    case I_P80: m = 0x005000u; break;
    case I_P85: m = 0x006000u; break;
    case I_P90: m = 0x004000u; break;
    case I_P100: m = 0x020020u; break;
    case I_P110: m = 0x040000u; break;
    case I_P120: m = 0x080004u; break;
    case I_P130: m = 0x200000u; break;
    case I_P135: m = 0x000002u; break;
    default: break;
    }
    return (int)((m >> novo) & 1u);
}

#endif /* CLP_GRAFO_H */
