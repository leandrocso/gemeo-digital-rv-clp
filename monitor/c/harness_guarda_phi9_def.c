/* harness_guarda_phi9_def.c -- Fase 4 (veio do mutante M5c, guarda de phi9 sempre ligada): a guarda de phi9 e exatamente ent(P20):
 * guarda_phi9 == 1 <=> algum registro esta em idx_inicio. */
#include "guarda.h"
int nondet_int(void);
int main(void)
{
    int n = nondet_int(), ini = nondet_int(), st[3], i, existe = 0;
    __ESBMC_assume(n >= 0 && n <= 3);
    for (i = 0; i < 3; i++) { st[i] = nondet_int(); if (i < n && st[i] == ini) existe = 1; }
    __ESBMC_assert(guarda_phi9(n, st, ini) == existe, "guarda_phi9 == ent(P20)");
    return 0;
}
