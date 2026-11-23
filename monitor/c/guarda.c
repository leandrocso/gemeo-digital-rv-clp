/* guarda.c -- ver guarda.h. Camada sobre monitor_core.c (nao o altera). Espelho de guarda.py. */
#include "guarda.h"

int guarda_prazo(double limite)
{
    if (nao_finito(limite)) {
        return 1;                      /* limite invalido: a guarda fica ligada e o nucleo reprova */
    }
    return limite < GUARDA_SEM_PRAZO ? 1 : 0;
}

int guarda_publicacao(double t_no_passo, double atraso)
{
    if (atraso > 0.0 && t_no_passo < atraso) {
        return 0;                      /* janela de publicacao: o PC ainda pode estar vendo o passo anterior */
    }
    return 1;
}

int guarda_ativa(double limite, double t_no_passo, double atraso)
{
    if (guarda_prazo(limite) == 0) {
        return 0;
    }
    return guarda_publicacao(t_no_passo, atraso);
}

int guarda_phi8_dispensa(int s, double t_in, double t_out, const double *t_max_por_fase, int num_estados, double atraso)
{
    double limite;
    if (s < 0 || s >= num_estados) {
        return 0;                      /* estado invalido: o nucleo acusa divergencia de modelo */
    }
    limite = t_max_por_fase[s];
    if (nao_finito(t_in) || nao_finito(t_out) || nao_finito(limite)) {
        return 0;                      /* entrada nao finita: o nucleo acusa */
    }
    if (t_out == TIMESTAMP_INEXISTENTE) {
        return 0;                      /* o passo nunca saiu: o nucleo acusa (caso (b)) */
    }
    return guarda_ativa(limite, t_out - t_in, atraso) == 0 ? 1 : 0;
}

CheckResult check_phi8_guardado(int n, const int *states, const double *t_in, const double *t_out,
                                const double *t_max_por_fase, int num_estados, double atraso)
{
    CheckResult r;
    int i = 0;
    while (i < n) {
        if (guarda_phi8_dispensa(states[i], t_in[i], t_out[i], t_max_por_fase, num_estados, atraso) == 0) {
            r = check_phi4_duracao_fases(1, &states[i], &t_in[i], &t_out[i], t_max_por_fase, num_estados);
            if (r.violado == 1) {
                r.indice_fase = i;     /* o nucleo viu um traco de 1 registro: devolve a posicao real */
                return r;
            }
        }
        i = i + 1;
    }
    r.violado = 0;
    r.indice_fase = -1;
    r.valor_observado = 0.0;
    r.limite = 0.0;
    return r;
}

int guarda_phi9(int n, const int *states, int idx_fase_inicio)
{
    return guarda_fase_presente(n, states, idx_fase_inicio);
}

CheckResult check_phi9_guardado(int n, const int *states, const double *t_in, const double *t_out,
                                int idx_fase_inicio, int idx_fase_fim, double t_ciclo_max)
{
    CheckResult r;
    if (guarda_phi9(n, states, idx_fase_inicio) == 0) {
        r.violado = 0;
        r.indice_fase = -1;
        r.valor_observado = 0.0;
        r.limite = t_ciclo_max;
        return r;
    }
    return check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max);
}

int guarda_fase_presente(int n, const int *states, int idx_fase)
{
    int i = 0;
    while (i < n) {
        if (states[i] == idx_fase) {
            return 1;
        }
        i = i + 1;
    }
    return 0;
}

CheckResult check_janela_guardada(int n, const int *states, const double *valor, int idx_fase, double minimo, double maximo)
{
    CheckResult r;
    if (guarda_fase_presente(n, states, idx_fase) == 0) {
        r.violado = 0;
        r.indice_fase = -1;
        r.valor_observado = 0.0;
        r.limite = maximo;
        return r;
    }
    return check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo);
}

CheckResult check_perda_guardada(int n, const int *states, const double *valor, int idx_fase, double limite)
{
    CheckResult r;
    if (guarda_fase_presente(n, states, idx_fase) == 0) {
        r.violado = 0;
        r.indice_fase = -1;
        r.valor_observado = 0.0;
        r.limite = limite;
        return r;
    }
    return check_perda_maxima(n, states, valor, idx_fase, limite);
}
