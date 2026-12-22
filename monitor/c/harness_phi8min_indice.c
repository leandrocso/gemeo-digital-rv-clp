/* harness_phi8min_indice.c -- reforco (b): estado corrompido nunca indexa t_min fora dos limites e e violacao (mata MUT=6). Um registro, estado livre. */
#include "phi8min.h"
int nondet_int(void);
double nondet_double(void);
int main(void)
{
    int s = nondet_int(), ap = nondet_int(), ne = nondet_int(), i;
    double ti = nondet_double(), to = nondet_double(), tmin[24];
    CheckResult r;
    __ESBMC_assume(ne >= 1 && ne <= 24);
    __ESBMC_assume(ap == 0 || ap == 1);
    for (i = 0; i < 24; i++) { tmin[i] = nondet_double(); __ESBMC_assume(tmin[i] >= 0.0 && tmin[i] <= 300.0); }
    __ESBMC_assume(ti >= 0.0 && ti <= 1000.0 && to >= 0.0 && to <= 1000.0);
    r = check_phi8min_duracao(1, &s, &ti, &to, tmin, &ap, ne);
    if (s < 0 || s >= ne) __ESBMC_assert(r.violado == 1 && r.indice_fase == 0, "phi8min: estado fora da faixa e violacao (guarda de indice)");
    return 0;
}
