/* buchi_tabelas.h -- GERADO por gerar_liveness_clp.py a partir de buchi_spot/buchi_spot.json. NAO EDITAR.
 * Propriedade:  phi = G( ini -> F( fim | alm ) )      negacao: F( ini & G( !fim & !alm ) )
 * Automato de Buchi da negacao GERADO PELO SPOT (ltl2tgba (spot) 2.16.3):  ltl2tgba -B -H -f '!G(ini -> F(fim | alm))'
 * sha256 do HOA = fc387814748e0629cc920166b78a77e50255345345a4d86dcc0a495fa8cd9bfa; gerado em 2026-12-03T00:11:29+00:00. Provas (decisao exata do Spot, ver
 * buchi_spot/evidencias/): L(Spot) == L(!phi), == automato a mao da v31, L(Spot) x L(phi) vazio.
 * 2 estados; inicial 0; aceitadores [1]. HOA (no HOA a ordem das proposicoes e a do Spot):
 *     Start: 0
 *     AP: 3 "ini" "alm" "fim"
 *     Acceptance: 1 Inf(0)
 *     State: 0
 *     [t] 0
 *     [0&!1&!2] 1
 *     State: 1 {0}
 *     [!1&!2] 1
 * Macroestado S = conjunto de estados do automato (bit q = estado q). Letra = ini | fim<<1 | alm<<2.
 * As 4 tabelas foram calculadas pelo Spot (universal = complemento vazio: exato, sem busca por forca bruta).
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
