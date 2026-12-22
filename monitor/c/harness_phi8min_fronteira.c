/* harness_phi8min_fronteira.c -- fronteira EXATA de phi8min numa posicao (reforco b): com a guarda ligada e o passo fechado,
 * violado <=> dur < t_min (dur == t_min NAO viola); com a guarda desligada nunca viola; passo aberto nunca viola. */
#include "phi8min.h"
double nondet_double(void);
int nondet_int(void);
int main(void)
{
    double t_in = nondet_double(), t_out = nondet_double(), tmin = nondet_double();
    int s = 0, ap = nondet_int();
    CheckResult r;
    __ESBMC_assume(ap == 0 || ap == 1);
    __ESBMC_assume(t_in >= 0.0 && t_in <= 1000.0 && tmin >= 0.0 && tmin <= 300.0);
    __ESBMC_assume(t_out == TIMESTAMP_INEXISTENTE || (t_out >= 0.0 && t_out <= 1000.0));
    r = check_phi8min_duracao(1, &s, &t_in, &t_out, &tmin, &ap, 1);
    if (ap == 0) __ESBMC_assert(r.violado == 0, "phi8min: guarda desligada nao acusa");
    if (ap == 1 && t_out == TIMESTAMP_INEXISTENTE) __ESBMC_assert(r.violado == 0, "phi8min: passo aberto nao acusa");
    if (ap == 1 && t_out != TIMESTAMP_INEXISTENTE)
        __ESBMC_assert((r.violado == 1) == (t_out - t_in < tmin), "phi8min: violado <=> duracao < t_min (fronteira exata)");
    return 0;
}
