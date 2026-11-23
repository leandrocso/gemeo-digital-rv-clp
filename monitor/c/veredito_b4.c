/*
 * veredito_b4.c -- veredito de 4 valores (B4) sobre as funcoes check_* do nucleo. Ver veredito_b4.h.
 * Mesmo estilo do nucleo: so int e double, sem biblioteca padrao (o ESBMC no Windows nao traz os headers).
 */

#include "veredito_b4.h"

int b4_definitivo(int v)
{
    return (v == B4_VIOL_DEF || v == B4_OK_DEF) ? 1 : 0;
}

int b4_conjuncao(int a, int b)
{
    return (a < b) ? a : b;
}

int b4_safety(int violado, int done, int anterior)
{
    if (b4_definitivo(anterior)) {
        return anterior;
    }
    if (violado) {
        return B4_VIOL_DEF;
    }
    return done ? B4_OK_DEF : B4_OK_PRES;
}

int b4_guarded(int violado, int guarda, int done, int anterior)
{
    if (b4_definitivo(anterior)) {
        return anterior;
    }
    if (violado) {
        return B4_VIOL_DEF;
    }
    if (done) {
        return B4_OK_DEF;
    }
    if (guarda == 0) {
        return anterior;        /* guarda falsa: a checagem fica suspensa e o veredito anterior e mantido */
    }
    return B4_OK_PRES;
}

int b4_resposta(int violado, int resposta_devida, int done, int anterior)
{
    if (b4_definitivo(anterior)) {
        return anterior;
    }
    if (violado) {
        return B4_VIOL_DEF;
    }
    if (done) {
        return B4_OK_DEF;
    }
    return resposta_devida ? B4_VIOL_PRES : B4_OK_PRES;
}

/* 1 se alguma posicao do traco esta na fase `idx_fase` (a guarda de G(estado = fase -> ...)). */
static int fase_presente(int n, const int *states, int idx_fase)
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

int b4_janela(int n, const int *states, const double *valor, int idx_fase, double minimo, double maximo,
              int done, int anterior)
{
    CheckResult r = check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo);
    return b4_guarded(r.violado, fase_presente(n, states, idx_fase), done, anterior);
}

int b4_perda(int n, const int *states, const double *valor, int idx_fase, double limite,
             int done, int anterior)
{
    CheckResult r = check_perda_maxima(n, states, valor, idx_fase, limite);
    return b4_guarded(r.violado, fase_presente(n, states, idx_fase), done, anterior);
}

int b4_phi7(int id_falha_ciclo, int codigo_falha_proibido, int done, int anterior)
{
    CheckResult r = check_falha_nao_reportada(id_falha_ciclo, codigo_falha_proibido);
    return b4_safety(r.violado, done, anterior);
}

int b4_phi8(int n, const int *states, const double *t_in, const double *t_out, const double *t_max_por_fase,
            int num_estados, int ultimo_aberto, int done, int anterior)
{
    CheckResult r = check_phi4_duracao_fases(n, states, t_in, t_out, t_max_por_fase, num_estados);
    int devida = 0;
    /* r.violado == 0 garante que todos os estados sao validos (guarda de limites do nucleo), entao o acesso abaixo e seguro. */
    if (r.violado == 0 && ultimo_aberto && n > 0) {
        devida = (t_max_por_fase[states[n - 1]] < B4_LIMITE_SEM_PRAZO) ? 1 : 0;
    }
    return b4_resposta(r.violado, devida, done, anterior);
}

int b4_phi9(int n, const int *states, const double *t_in, const double *t_out, int idx_fase_inicio,
            int idx_fase_fim, double t_ciclo_max, int done, int anterior)
{
    CheckResult r = check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max);
    int violado = r.violado;
    int devida = 0;
    if (r.violado == 1 && r.indice_fase == -1 && n > 0 && done == 0) {
        /* O nucleo acusa "ciclo sem fim" como violacao. Com o ciclo EM ANDAMENTO e ate o prazo estourar, isso e uma
         * resposta PENDENTE: o tempo decorrido (fim_atual - inicio) ainda cabe em t_ciclo_max. Com done == 1 o ciclo
         * acabou sem o fim: violacao definitiva. */
        double fim = t_out[n - 1];
        if (fim == TIMESTAMP_INEXISTENTE) {
            fim = t_in[n - 1];
        }
        if (nao_finito(fim) == 0 && nao_finito(r.valor_observado) == 0 && nao_finito(r.limite) == 0
            && r.valor_observado <= r.limite) {
            violado = 0;
            devida = 1;
        }
    }
    if (r.violado == 0 && r.indice_fase >= 0) {
        /* O fim do ciclo ocorreu dentro do prazo: a resposta foi cumprida e nada mais pode violar phi9. */
        return b4_definitivo(anterior) ? anterior : B4_OK_DEF;
    }
    return b4_resposta(violado, devida, done, anterior);
}

int b4_phi10(int n, const int *states, const int *edge_from, const int *edge_to, int num_edges, int inicial,
             int done, int anterior)
{
    CheckResult r = check_transicoes_validas(n, states, edge_from, edge_to, num_edges, inicial);
    return b4_guarded(r.violado, (n >= 2) ? 1 : 0, done, anterior);
}
