/* phi8min.c -- ver phi8min.h. -DMUT=n compila um MUTANTE (so para a campanha de mutacao; o padrao MUT=0 e o original):
 *   1 fronteira: <= em vez de <          2 ignora a guarda aplica[]          3 comeca em i = 1 (pula o 1o registro)
 *   4 sempre OK                          5 passo aberto conta como violacao  6 sem guarda de estado (indexa direto)
 *   7 limite trocado: usa t_min + 1 s    8 nao finito aceito                  */
#include "phi8min.h"
#ifndef MUT
#define MUT 0
#endif
CheckResult check_phi8min_duracao(int n, const int *states, const double *t_in, const double *t_out,
                                  const double *t_min_por_fase, const int *aplica, int num_estados)
{
    CheckResult r;
#if MUT == 3
    int i = 1;
#else
    int i = 0;
#endif
#if MUT == 4
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = 0.0;
    return r;
#endif
    while (i < n) {
        int s = states[i];
#if MUT != 6
        if (s < 0 || s >= num_estados) {
            r.violado = 1; r.indice_fase = i; r.valor_observado = 0.0; r.limite = 0.0;
            return r;
        }
#endif
#if MUT == 2
        if (1) {
#else
        if (aplica[i]) {
#endif
            double limite = t_min_por_fase[s];
#if MUT == 7
            limite = limite + 1.0;
#endif
#if MUT != 8
            if (nao_finito(t_in[i]) || nao_finito(t_out[i]) || nao_finito(limite)) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = 0.0; r.limite = limite;
                return r;
            }
#endif
            if (t_out[i] == TIMESTAMP_INEXISTENTE) {
#if MUT == 5
                r.violado = 1; r.indice_fase = i; r.valor_observado = TIMESTAMP_INEXISTENTE; r.limite = limite;
                return r;
#endif
            } else {
                double dur = t_out[i] - t_in[i];
#if MUT == 1
                if (dur <= limite) {
#else
                if (dur < limite) {
#endif
                    r.violado = 1; r.indice_fase = i; r.valor_observado = dur; r.limite = limite;
                    return r;
                }
            }
        }
        i = i + 1;
    }
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = 0.0;
    return r;
}
