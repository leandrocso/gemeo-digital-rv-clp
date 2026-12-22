/* harness_lema_phi8_irrevog_b.c -- reforco (b): lema L1 com um passo e um limite (versao enxuta do L1, que deu TO): a violacao de phi8 num registro e monotona em t_out. */
#include "monitor_core.h"
double nondet_double(void);
int main(void)
{
    int s = 0;
    double ti = nondet_double(), to = nondet_double(), to2 = nondet_double(), lim = nondet_double();
    CheckResult r1, r2;
    __ESBMC_assume(ti >= 0.0 && ti <= 1000.0 && to >= 0.0 && to <= 1000.0 && to2 >= to && to2 <= 1000.0 && lim >= 0.0 && lim <= 300.0);
    r1 = check_phi4_duracao_fases(1, &s, &ti, &to, &lim, 1);
    r2 = check_phi4_duracao_fases(1, &s, &ti, &to2, &lim, 1);
    if (r1.violado) __ESBMC_assert(r2.violado == 1, "L1b: violacao de phi8 monotona em t_out");
    return 0;
}
