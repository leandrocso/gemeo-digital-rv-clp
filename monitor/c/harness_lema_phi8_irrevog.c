/* harness_lema_phi8_irrevog.c -- LEMA L1 (reforco b) para fechar B3.4 por composicao. Um registro, sem limite de traco:
 * se o registro viola phi8 com saida t_out (finita, nao sentinela), continua violando com qualquer t_out2 >= t_out.
 * Com soundness + completeness de check_phi4_duracao_fases (ja provados) isto da a irrevogabilidade sobre o prefixo:
 * a 1a violacao do prefixo (indice j) continua no traco estendido (registros < j iguais; registro j so pode ter t_out
 * maior, se era o passo aberto), entao o traco estendido tambem viola, com indice <= j. */
#include "monitor_core.h"
int nondet_int(void);
double nondet_double(void);
int main(void)
{
    int s = nondet_int(), ne = nondet_int();
    double t_in = nondet_double(), t_out = nondet_double(), t_out2 = nondet_double(), lim[24];
    int i;
    CheckResult r1, r2;
    __ESBMC_assume(ne >= 1 && ne <= 24);
    for (i = 0; i < 24; i++) { lim[i] = nondet_double(); __ESBMC_assume(lim[i] >= 0.0 && lim[i] <= 1.0e9); }
    __ESBMC_assume(t_in >= 0.0 && t_in <= 1000.0 && t_out >= 0.0 && t_out <= 1000.0);
    __ESBMC_assume(t_out2 >= t_out && t_out2 <= 1.0e6);
    r1 = check_phi4_duracao_fases(1, &s, &t_in, &t_out, lim, ne);
    r2 = check_phi4_duracao_fases(1, &s, &t_in, &t_out2, lim, ne);
    if (r1.violado) __ESBMC_assert(r2.violado == 1 && r2.indice_fase == 0, "L1: violacao de phi8 num registro e monotona em t_out");
    return 0;
}
