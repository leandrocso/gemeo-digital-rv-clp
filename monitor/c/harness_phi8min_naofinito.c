/* harness_phi8min_naofinito.c -- com a guarda ligada, NaN ou infinito em t_in, t_out ou t_min e violacao (fail-safe).
 * Rodar COM --nan-check. */
#include "phi8min.h"
double nondet_double(void);
int main(void)
{
    double t_in = nondet_double(), t_out = nondet_double(), tmin = nondet_double();
    int s = 0, ap = 1;
    CheckResult r;
    __ESBMC_assume(nao_finito(t_in) || nao_finito(t_out) || nao_finito(tmin));
    r = check_phi8min_duracao(1, &s, &t_in, &t_out, &tmin, &ap, 1);
    __ESBMC_assert(r.violado == 1 && r.indice_fase == 0, "phi8min: entrada nao finita com guarda ligada e violacao");
    return 0;
}
