/* harness_phi8_fronteira.c -- Fase 4 (veio do mutante M4, +1 s no prazo de phi8, que a suite nao enxergava): fronteira EXATA do prazo de phi8 numa posicao:
 * violado <=> dur > limite (dur == limite NAO viola). Mesmo estilo das provas de perda e janela. Faixas: tempos em [0, 1000] s, limite em [0, 300] s. */
#include "monitor_core.h"
double nondet_double(void);
int main(void)
{
    double t_in = nondet_double(), t_out = nondet_double(), limite = nondet_double();
    int s = 0;
    CheckResult r;
    __ESBMC_assume(t_in >= 0.0 && t_in <= 1000.0 && t_out >= 0.0 && t_out <= 1000.0 && limite >= 0.0 && limite <= 300.0);
    r = check_phi4_duracao_fases(1, &s, &t_in, &t_out, &limite, 1);
    __ESBMC_assert((r.violado == 1) == (t_out - t_in > limite), "phi8: violado <=> duracao > limite (fronteira exata)");
    return 0;
}
