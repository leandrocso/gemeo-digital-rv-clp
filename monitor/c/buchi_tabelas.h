/* buchi_tabelas.h -- GERADO por gerar_liveness_clp.py a partir de liveness_clp.py. NAO EDITAR.
 * Propriedade:  phi = G( ini -> F( fim | alm ) )      negacao: F( ini & G( !fim & !alm ) )
 * Automato de Buchi da negacao (2 estados; q1 aceitador; feito a mao e validado por forca bruta -- ver tests/test_liveness_clp.py):
 *     q0 --true--> q0          q0 --(ini & !fim & !alm)--> q1          q1 --(!fim & !alm)--> q1
 * Macroestado S = conjunto de estados do automato (bit0 = q0, bit1 = q1). Letra = ini | fim<<1 | alm<<2.
 *   BUCHI_DELTA[S][l]     proximo macroestado
 *   BUCHI_STUTTER[S][l]   S . l^omega e aceita?  (1 => phi violada se o estado atual se repetir: bottom-p)
 *   BUCHI_VAZIO[S]        linguagem vazia = BAD PREFIX de !phi  => phi satisfeita definitivamente (top)
 *   BUCHI_UNIVERSAL[S]    linguagem = tudo = GOOD PREFIX de !phi => phi violada definitivamente (bottom) */
#ifndef BUCHI_TABELAS_H
#define BUCHI_TABELAS_H

#define BUCHI_NS 4
#define BUCHI_NL 8
#define BUCHI_S0 1

static const int BUCHI_DELTA[4][8] = {
    {0, 0, 0, 0, 0, 0, 0, 0},
    {1, 3, 1, 1, 1, 1, 1, 1},
    {2, 2, 0, 0, 0, 0, 0, 0},
    {3, 3, 1, 1, 1, 1, 1, 1}
};

static const int BUCHI_STUTTER[4][8] = {
    {0, 0, 0, 0, 0, 0, 0, 0},
    {0, 1, 0, 0, 0, 0, 0, 0},
    {1, 1, 0, 0, 0, 0, 0, 0},
    {1, 1, 0, 0, 0, 0, 0, 0}
};

static const int BUCHI_VAZIO[BUCHI_NS]     = {1, 0, 0, 0};
static const int BUCHI_UNIVERSAL[BUCHI_NS] = {0, 0, 0, 0};

/* Mesmas tabelas EMPACOTADAS em constantes inteiras (o monitor usa estas: o ESBMC resolve deslocamento de bits bem mais
 * rapido que vetor indexado por valor simbolico). DELTA: 2 bits por entrada, bit 2*(S*8+l); STUTTER: 1 bit, bit S*8+l;
 * VAZIO/UNIVERSAL: 1 bit, bit S. Conferido contra as tabelas acima em tests/test_liveness_clp.py. */
#define BUCHI_DELTA_PACK   0x555f000a555d0000ULL
#define BUCHI_STUTTER_PACK 0x03030200ULL
#define BUCHI_VAZIO_PACK   0x1ULL
#define BUCHI_UNIVERSAL_PACK 0x0ULL
#define BUCHI_DELTA_AT(S, l)   ((int)((BUCHI_DELTA_PACK >> (2 * ((S) * 8 + (l)))) & 3ULL))
#define BUCHI_STUTTER_AT(S, l) ((int)((BUCHI_STUTTER_PACK >> ((S) * 8 + (l))) & 1ULL))
#define BUCHI_VAZIO_AT(S)      ((int)((BUCHI_VAZIO_PACK >> (S)) & 1ULL))
#define BUCHI_UNIVERSAL_AT(S)  ((int)((BUCHI_UNIVERSAL_PACK >> (S)) & 1ULL))

#endif /* BUCHI_TABELAS_H */
