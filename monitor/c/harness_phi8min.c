/* harness_phi8min.c -- prova SIMBOLICA de check_phi8min_duracao (reforco b): contrato, seguranca de indice, SOUNDNESS
 * (violacao reportada e real e e a primeira) e COMPLETUDE para um indice k livre (mesma tecnica de harness_phi4_completude.c).
 * states[] totalmente livre (pode vir corrompido); aplica[] livre em {0,1}; tempos em [0, 1000] s; t_min em [0, 300] s.
 * -DMAX_N=k muda o tamanho do traco (padrao 8). Sem --nan-check (subtracao de double; harness_phi8min_naofinito.c cobre NaN). */
#include "phi8min.h"
#ifndef MAX_N
#define MAX_N 8
#endif
#define MAX_ESTADOS 24
int nondet_int(void);
double nondet_double(void);
static int viola_rec(int s, int ap, double ti, double to, const double *tmin, int ne)
{
    if (s < 0 || s >= ne) return 1;
    if (!ap) return 0;
    if (to == TIMESTAMP_INEXISTENTE) return 0;
    return (to - ti < tmin[s]) ? 1 : 0;
}
int main(void)
{
    int n = nondet_int(), num_estados = nondet_int(), i;
    int states[MAX_N], aplica[MAX_N];
    double t_in[MAX_N], t_out[MAX_N], t_min[MAX_ESTADOS];
    CheckResult r;
    __ESBMC_assume(n >= 0 && n <= MAX_N);
    __ESBMC_assume(num_estados >= 1 && num_estados <= MAX_ESTADOS);
    for (i = 0; i < MAX_ESTADOS; i++) { t_min[i] = nondet_double(); __ESBMC_assume(t_min[i] >= 0.0 && t_min[i] <= 300.0); }
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        aplica[i] = nondet_int(); __ESBMC_assume(aplica[i] == 0 || aplica[i] == 1);
        t_in[i] = nondet_double(); __ESBMC_assume(t_in[i] >= 0.0 && t_in[i] <= 1000.0);
        t_out[i] = nondet_double();
        __ESBMC_assume(t_out[i] == TIMESTAMP_INEXISTENTE || (t_out[i] >= 0.0 && t_out[i] <= 1000.0));
    }
    r = check_phi8min_duracao(n, states, t_in, t_out, t_min, aplica, num_estados);
    __ESBMC_assert(r.violado == 0 || r.violado == 1, "phi8min: violado e 0 ou 1");
    __ESBMC_assert(r.indice_fase == -1 || (r.indice_fase >= 0 && r.indice_fase < n), "phi8min: indice -1 ou valido");
    __ESBMC_assert((r.violado == 1) == (r.indice_fase >= 0), "phi8min: violacao aponta posicao; OK devolve -1");
    if (r.indice_fase >= 0) {
        int j = r.indice_fase;
        __ESBMC_assert(viola_rec(states[j], aplica[j], t_in[j], t_out[j], t_min, num_estados),
                       "phi8min: SOUNDNESS -- o registro reportado viola de fato");
        if (states[j] >= 0 && states[j] < num_estados && aplica[j]) {
            __ESBMC_assert(r.valor_observado == t_out[j] - t_in[j] && r.limite == t_min[states[j]],
                           "phi8min: valor_observado = duracao real e limite = t_min do passo");
        }
    }
    {   /* COMPLETUDE / primeira violacao para um k livre */
        int k = nondet_int();
        int ate = (r.indice_fase >= 0) ? r.indice_fase : n;
        __ESBMC_assume(k >= 0 && k < MAX_N);
        if (k < ate) {
            __ESBMC_assert(!viola_rec(states[k], aplica[k], t_in[k], t_out[k], t_min, num_estados),
                           "phi8min: COMPLETUDE -- nenhum registro anterior ao reportado (ou do traco OK) viola");
        }
    }
    return 0;
}
