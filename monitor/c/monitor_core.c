/*
 * monitor_core.c -- implementacao (ver monitor_core.h e monitor_core.py para
 * o contrato/documentacao completa de cada funcao). Porte LINHA A LINHA da
 * versao Python ja validada contra 18.996 ciclos reais da receita 13 "Recipe A" --
 * nenhuma logica nova foi introduzida aqui, so a traducao de sintaxe.
 */

#include "monitor_core.h"

/* NaN: x != x. Infinitos: fora de [-DBL_MAX, DBL_MAX]. Sem libc (sem isnan/isinf). */
int nao_finito(double x)
{
    return (x != x || x > DBL_MAX_C || x < -DBL_MAX_C) ? 1 : 0;
}

CheckResult check_janela_na_fase(int n, const int *states, const double *valor,
                                  int idx_fase, double minimo, double maximo)
{
    CheckResult r;
    int i = 0;
    while (i < n) {
        if (states[i] == idx_fase) {
            double v = valor[i];
            /* NaN/infinito (no valor ou nos limites) e violacao -- ver nao_finito(). */
            if (nao_finito(v) || nao_finito(minimo) || nao_finito(maximo)) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = v;
                r.limite = (v < 0.0) ? minimo : maximo;
                return r;
            }
            if (v < minimo) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = v; r.limite = minimo;
                return r;
            }
            /* Fronteira ABERTA no topo: v == maximo TAMBEM viola (ver monitor_core.h). */
            if (v >= maximo) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = v; r.limite = maximo;
                return r;
            }
            r.violado = 0; r.indice_fase = i; r.valor_observado = v; r.limite = maximo;
            return r;
        }
        i = i + 1;
    }
    /* fase ausente -> vacuamente OK */
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = maximo;
    return r;
}

CheckResult check_perda_maxima(int n, const int *states, const double *valor,
                                int idx_fase, double limite)
{
    CheckResult r;
    int i = 0;
    while (i < n) {
        if (states[i] == idx_fase) {
            double v = valor[i];
            /* NaN/infinito (no valor ou no limite) e violacao -- ver nao_finito(). */
            if (nao_finito(v) || nao_finito(limite)) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = v; r.limite = limite;
                return r;
            }
            /* Fronteira FECHADA no topo: so v > limite viola (ver monitor_core.h). */
            if (v > limite) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = v; r.limite = limite;
                return r;
            }
            r.violado = 0; r.indice_fase = i; r.valor_observado = v; r.limite = limite;
            return r;
        }
        i = i + 1;
    }
    /* fase ausente -> vacuamente OK */
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = limite;
    return r;
}

CheckResult check_falha_nao_reportada(int id_falha_ciclo, int codigo_falha_proibido)
{
    CheckResult r;
    r.indice_fase = -1;
    r.valor_observado = (double)id_falha_ciclo;
    r.limite = (double)codigo_falha_proibido;
    r.violado = (id_falha_ciclo == codigo_falha_proibido) ? 1 : 0;
    return r;
}

CheckResult check_phi4_duracao_fases(int n, const int *states, const double *t_in,
                                      const double *t_out, const double *t_max_por_fase,
                                      int num_estados)
{
    CheckResult r;
    int i = 0;
    while (i < n) {
        int s = states[i];
        /* Guarda de limites de vetor -- o ESBMC verifica isto (ver harness_phi4_soundness.c). */
        if (s < 0 || s >= num_estados) {
            r.violado = 1; r.indice_fase = i; r.valor_observado = 0.0; r.limite = 0.0;
            return r;
        }
        {
            double limite = t_max_por_fase[s];
            /* timestamp ou limite NaN/infinito: nao ha duracao valida -> violacao.
             * (o sentinela TIMESTAMP_INEXISTENTE = -1.0 e finito e segue para o caso (b).) */
            if (nao_finito(t_in[i]) || nao_finito(t_out[i]) || nao_finito(limite)) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = 0.0; r.limite = limite;
                return r;
            }
            if (t_out[i] == TIMESTAMP_INEXISTENTE) {
                r.violado = 1; r.indice_fase = i; r.valor_observado = TIMESTAMP_INEXISTENTE; r.limite = limite;
                return r;
            }
            {
                double dur = t_out[i] - t_in[i];
                if (dur > limite) {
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

CheckResult check_transicoes_validas(int n, const int *states, const int *edge_from,
                                      const int *edge_to, int num_edges, int inicial)
{
    CheckResult r;
    int i;
    if (n > 0 && inicial >= 0 && states[0] != inicial) {
        r.violado = 1; r.indice_fase = 0; r.valor_observado = (double)states[0]; r.limite = (double)inicial;
        return r;
    }
    i = 1;
    while (i < n) {
        int a = states[i - 1];
        int b = states[i];
        int achou = 0;
        int k = 0;
        while (k < num_edges) {
            if (edge_from[k] == a && edge_to[k] == b) {
                achou = 1;
            }
            k = k + 1;
        }
        if (achou == 0) {
            r.violado = 1; r.indice_fase = i; r.valor_observado = (double)b; r.limite = (double)a;
            return r;
        }
        i = i + 1;
    }
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = 0.0;
    return r;
}

CheckResult check_phi5_duracao_ciclo(int n, const int *states, const double *t_in,
                                      const double *t_out, int idx_fase_inicio,
                                      int idx_fase_fim, double t_ciclo_max)
{
    CheckResult r;
    int i = 0;
    while (i < n && states[i] != idx_fase_inicio) {
        i = i + 1;
    }
    if (i >= n) {
        r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = t_ciclo_max;
        return r;
    }
    {
        double t_start = t_in[i];
        int j = i;
        if (nao_finito(t_start) || nao_finito(t_ciclo_max)) {
            r.violado = 1; r.indice_fase = i; r.valor_observado = 0.0; r.limite = t_ciclo_max;
            return r;  /* relogio de inicio invalido -> violacao */
        }
        while (j < n && states[j] != idx_fase_fim) {
            j = j + 1;
        }
        if (j < n) {
            double dur;
            if (nao_finito(t_in[j])) {
                r.violado = 1; r.indice_fase = j; r.valor_observado = 0.0; r.limite = t_ciclo_max;
                return r;
            }
            dur = t_in[j] - t_start;
            if (dur > t_ciclo_max) {
                r.violado = 1; r.indice_fase = j; r.valor_observado = dur; r.limite = t_ciclo_max;
                return r;
            }
            r.violado = 0; r.indice_fase = j; r.valor_observado = dur; r.limite = t_ciclo_max;
            return r;
        }
        {
            int last = n - 1;
            double fim = t_out[last];
            if (fim == TIMESTAMP_INEXISTENTE) {
                fim = t_in[last];
            }
            if (nao_finito(fim)) {
                r.violado = 1; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = t_ciclo_max;
                return r;
            }
            r.violado = 1; r.indice_fase = -1; r.valor_observado = fim - t_start; r.limite = t_ciclo_max;
            return r;
        }
    }
}

CheckResult check_phi6_sequencia_ativa(int n, const int *states,
                                        const int *active_sequence, int num_active)
{
    CheckResult r;
    int m = (n < num_active) ? n : num_active;
    int i = 0;
    while (i < m) {
        if (states[i] != active_sequence[i]) {
            r.violado = 1; r.indice_fase = i;
            r.valor_observado = (double)states[i];
            r.limite = (double)active_sequence[i];
            return r;
        }
        i = i + 1;
    }
    if (n < num_active) {
        r.violado = 1; r.indice_fase = -2; r.valor_observado = (double)n; r.limite = (double)num_active;
        return r;
    }
    if (n > num_active) {
        r.violado = 1; r.indice_fase = -3; r.valor_observado = (double)n; r.limite = (double)num_active;
        return r;
    }
    r.violado = 0; r.indice_fase = -1; r.valor_observado = 0.0; r.limite = 0.0;
    return r;
}
