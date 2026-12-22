/* harness_lema_phi8_prefixo.c -- versao DIRETA (sem composicao) do lema de prefixo de phi8 sobre o nucleo, para tentar
 * fechar B3.4 sem o veredito B4 por cima: prefixo sigma (n registros) e extensao sigma' (n2 >= n): registros < n-1 iguais,
 * registro n-1 com o mesmo passo e t_in e t_out' >= t_out, registros novos livres. Se sigma viola, sigma' viola com indice <= o
 * de sigma. -DMAX_N=k (padrao 3). */
#include "monitor_core.h"
#ifndef MAX_N
#define MAX_N 3
#endif
#define NE 24
int nondet_int(void);
double nondet_double(void);
int main(void)
{
    int n = nondet_int(), n2 = nondet_int(), ne = nondet_int(), i;
    int st[MAX_N], st2[MAX_N];
    double ti[MAX_N], to[MAX_N], ti2[MAX_N], to2[MAX_N], lim[NE];
    CheckResult r1, r2;
    __ESBMC_assume(n >= 1 && n <= n2 && n2 <= MAX_N && ne >= 1 && ne <= NE);
    for (i = 0; i < NE; i++) { lim[i] = nondet_double(); __ESBMC_assume(lim[i] >= 0.0 && lim[i] <= 1.0e9); }
    for (i = 0; i < MAX_N; i++) {
        st[i] = nondet_int(); ti[i] = nondet_double(); to[i] = nondet_double();
        __ESBMC_assume(ti[i] >= 0.0 && ti[i] <= 1000.0 && to[i] >= 0.0 && to[i] <= 1000.0);
        if (i < n - 1) { st2[i] = st[i]; ti2[i] = ti[i]; to2[i] = to[i]; }
        else if (i == n - 1) { st2[i] = st[i]; ti2[i] = ti[i]; to2[i] = nondet_double(); __ESBMC_assume(to2[i] >= to[i] && to2[i] <= 1.0e6); }
        else { st2[i] = nondet_int(); ti2[i] = nondet_double(); to2[i] = nondet_double();
               __ESBMC_assume(ti2[i] >= 0.0 && ti2[i] <= 1000.0 && (to2[i] == TIMESTAMP_INEXISTENTE || (to2[i] >= 0.0 && to2[i] <= 1000.0))); }
    }
    r1 = check_phi4_duracao_fases(n, st, ti, to, lim, ne);
    r2 = check_phi4_duracao_fases(n2, st2, ti2, to2, lim, ne);
    if (r1.violado) __ESBMC_assert(r2.violado == 1 && r2.indice_fase <= r1.indice_fase, "lema de prefixo: violacao de phi8 persiste na extensao");
    return 0;
}
