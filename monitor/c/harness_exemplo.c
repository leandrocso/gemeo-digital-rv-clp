/* Running example of the article (Recipe A, rear circuit, revision 45, anonymized cycle 3993) as a concrete ESBMC run on the C core.
 * esbmc harness_exemplo.c monitor_core.c --unwind 10 --overflow-check --nan-check --multi-property --z3
 * These are concrete checks (a test), not symbolic properties. */
#include "monitor_core.h"
int main(void)
{
    int s[6] = {0, 1, 2, 3, 4, 5};                       /* P20 P30 P50 P60 P80 P90 */
    double v[6] = {1.96, 0.0, 1.12, -0.22, 36.0, 0.0};
    __ESBMC_assert(check_janela_na_fase(6, s, v, 0, 1.0, 3.0).violado == 0, "phi1: P20 inside");
    __ESBMC_assert(check_perda_maxima(6, s, v, 1, 0.5).violado == 0, "phi2: P30 loss accepted");
    __ESBMC_assert(check_janela_na_fase(6, s, v, 2, 0.0, 4.0).violado == 0, "phi3: P50 inside");
    __ESBMC_assert(check_perda_maxima(6, s, v, 3, 0.5).violado == 0, "phi4: P60 loss accepted");
    __ESBMC_assert(check_janela_na_fase(6, s, v, 4, 1.0, 150.0).violado == 0, "phi5: P80 inside");
    CheckResult r = check_janela_na_fase(6, s, v, 5, 1.0, 4.0);
    __ESBMC_assert(r.violado == 1 && r.indice_fase == 5 && r.limite == 1.0, "phi6: P90 below MIN, limit crossed = MIN");
    return 0;
}
