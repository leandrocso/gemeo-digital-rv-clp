/*
 * harness_guarda.c -- prova SIMBOLICA (ESBMC) da GUARDA EXPLICITA (Fase 3): as funcoes *_guardado (guarda.c) chamam o nucleo
 * antigo (monitor_core.c, inalterado) e so decidem quando a obrigacao existe. Uma familia por compilacao: -DKIND=n
 *     1  as tres guardas (prazo, janela de publicacao, conjuncao) como funcoes puras
 *     2  janela e perda: guarda desligada -> nenhuma violacao; guarda ligada ou nao, resultado IGUAL ao do nucleo
 *     3  phi8 numa posicao: posicao dispensada -> o NUCLEO nao acusa; janela de 1 s coerente com o prazo
 *     4  phi8 no traco: check_phi8_guardado == check_phi4_duracao_fases (todos os campos)
 *     5  phi9: guarda desligada (sem ent(P20)) -> nenhuma violacao; check_phi9_guardado == check_phi5_duracao_ciclo
 *
 * Faixas: traco de ate MAX_N = 3 registros; estados LIVRES (inclusive fora de [0, NUM_EST), para cobrir o ramo "estado invalido");
 * tempos e limites doubles LIVRES (inclusive NaN/infinito), com as PRECONDICOES operacionais abaixo (kinds 3 e 4):
 *   P1  atraso finito e >= 0                         (plc_model: 1.0 online, 0.0 no lote)
 *   P2  limite do passo >= atraso, ou nao finito     (o vetor t_max e t x margem + atraso, com t >= 0)
 *   P3  duracao <= GUARDA_SEM_PRAZO se os tempos sao "normais" (um passo com 1e9 s = 31 anos nao existe; sem isto o
 *       prazo sentinela 1e9 viraria um prazo de verdade)
 *   P4  tempos FINITOS em [-1e100, 1e100] s (NaN e infinito continuam livres): sem isso a subtracao de dois doubles finitos
 *       gigantes estoura para infinito, o que o --overflow-check acusa ate em monitor_core.c (as provas 4a/4b da suite v19
 *       tambem limitam os tempos)
 * Sem --nan-check (como 4a/4b da suite): o nucleo rejeita NaN/infinito antes de subtrair; harness_naofinito.c prova isso.
 */

#include "guarda.h"

#ifndef KIND
#define KIND 1
#endif
#define MAX_N 3
#define NUM_EST 4

int nondet_int(void);
double nondet_double(void);

#define IGUAL(a, b) (((a) != (a) && (b) != (b)) || (a) == (b))
#define RES_IGUAIS(x, y) ((x).violado == (y).violado && (x).indice_fase == (y).indice_fase && \
                          IGUAL((x).valor_observado, (y).valor_observado) && IGUAL((x).limite, (y).limite))

/* tempo livre: NaN/infinito ou finito em [-1e100, 1e100] (P4) */
static double tempo_livre(void)
{
    double t = nondet_double();
    __ESBMC_assume(nao_finito(t) || (t >= -1.0e100 && t <= 1.0e100));
    return t;
}

static int normal(double t_in, double t_out)
{
    return nao_finito(t_in) == 0 && nao_finito(t_out) == 0 && t_out != TIMESTAMP_INEXISTENTE;
}

#if KIND == 1
int main(void)
{
    double lim = nondet_double();
    double t = nondet_double();
    double atraso = nondet_double();

    /* guarda de prazo */
    if (nao_finito(lim) == 0 && lim >= GUARDA_SEM_PRAZO) {
        __ESBMC_assert(guarda_prazo(lim) == 0, "guarda_prazo: limite finito >= sem-prazo desliga a guarda");
        __ESBMC_assert(guarda_ativa(lim, t, atraso) == 0, "guarda_ativa: passo sem prazo -> guarda desligada");
    }
    if (nao_finito(lim) == 1 || lim < GUARDA_SEM_PRAZO) {
        __ESBMC_assert(guarda_prazo(lim) == 1, "guarda_prazo: passo com prazo (ou limite invalido) liga a guarda");
    }
    /* janela de publicacao */
    if (atraso > 0.0 && t < atraso) {
        __ESBMC_assert(guarda_publicacao(t, atraso) == 0, "guarda_publicacao: dentro da janela -> desligada");
        __ESBMC_assert(guarda_ativa(lim, t, atraso) == 0, "guarda_ativa: dentro da janela -> desligada");
    }
    if (atraso <= 0.0 || t >= atraso || t != t) {
        __ESBMC_assert(guarda_publicacao(t, atraso) == 1, "guarda_publicacao: fora da janela (ou atraso nulo, ou tempo NaN) -> ligada");
    }
    /* conjuncao */
    __ESBMC_assert(guarda_ativa(lim, t, atraso) == (guarda_prazo(lim) && guarda_publicacao(t, atraso)),
                   "guarda_ativa == guarda_prazo AND guarda_publicacao");
    /* guarda ligada nos dois lados -> ligada */
    if (nao_finito(lim) == 0 && lim >= 0.0 && lim < GUARDA_SEM_PRAZO && (atraso <= 0.0 || t >= atraso)) {
        __ESBMC_assert(guarda_ativa(lim, t, atraso) == 1, "guarda_ativa: passo com prazo fora da janela -> ligada");
    }
    return 0;
}

#elif KIND == 2
int main(void)
{
    int n = nondet_int();
    int states[MAX_N];
    double valor[MAX_N];
    int idx = nondet_int();
    double mn = nondet_double();
    double mx = nondet_double();
    double lim = nondet_double();
    int i;
    CheckResult g, c;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        valor[i] = nondet_double();
    }

    /* janela */
    g = check_janela_guardada(n, states, valor, idx, mn, mx);
    c = check_janela_na_fase(n, states, valor, idx, mn, mx);
    if (guarda_fase_presente(n, states, idx) == 0) {
        __ESBMC_assert(g.violado == 0, "janela guardada: guarda desligada (fase ausente) -> nenhuma violacao");
        __ESBMC_assert(c.violado == 0, "janela: o NUCLEO tambem nao acusa com a fase ausente");
    }
    __ESBMC_assert(RES_IGUAIS(g, c), "janela guardada == check_janela_na_fase (todos os campos)");

    /* perda */
    g = check_perda_guardada(n, states, valor, idx, lim);
    c = check_perda_maxima(n, states, valor, idx, lim);
    if (guarda_fase_presente(n, states, idx) == 0) {
        __ESBMC_assert(g.violado == 0, "perda guardada: guarda desligada (fase ausente) -> nenhuma violacao");
        __ESBMC_assert(c.violado == 0, "perda: o NUCLEO tambem nao acusa com a fase ausente");
    }
    __ESBMC_assert(RES_IGUAIS(g, c), "perda guardada == check_perda_maxima (todos os campos)");
    return 0;
}

#elif KIND == 3
int main(void)
{
    int s = nondet_int();
    double t_max[NUM_EST];
    double t_in = tempo_livre();
    double t_out = tempo_livre();
    double atraso = nondet_double();
    int k;
    CheckResult c, g;

    for (k = 0; k < NUM_EST; k++) {
        t_max[k] = nondet_double();
    }
    __ESBMC_assume(nao_finito(atraso) == 0 && atraso >= 0.0);                        /* P1 */
    if (s >= 0 && s < NUM_EST) {
        __ESBMC_assume(!(t_max[s] < atraso));                                         /* P2 */
        if (normal(t_in, t_out)) {
            __ESBMC_assume(!(t_out - t_in > GUARDA_SEM_PRAZO));                       /* P3 */
        }
    }

    c = check_phi4_duracao_fases(1, &s, &t_in, &t_out, t_max, NUM_EST);
    g = check_phi8_guardado(1, &s, &t_in, &t_out, t_max, NUM_EST, atraso);

    if (guarda_phi8_dispensa(s, t_in, t_out, t_max, NUM_EST, atraso) == 1) {
        __ESBMC_assert(c.violado == 0, "phi8: posicao dispensada (guarda desligada) -> o nucleo NAO acusa violacao");
        __ESBMC_assert(g.violado == 0, "phi8 guardado: guarda desligada -> nenhuma violacao");
    }
    __ESBMC_assert(RES_IGUAIS(g, c), "phi8 guardado == check_phi4_duracao_fases numa posicao (guarda ligada ou desligada)");

    /* janela de publicacao: entrada normal, passo valido, duracao < atraso e prazo >= atraso -> dispensada */
    if (s >= 0 && s < NUM_EST && normal(t_in, t_out) && nao_finito(t_max[s]) == 0 && atraso > 0.0 && t_out - t_in < atraso) {
        __ESBMC_assert(guarda_phi8_dispensa(s, t_in, t_out, t_max, NUM_EST, atraso) == 1,
                       "phi8: passo dentro da janela de publicacao de 1 s -> guarda desligada");
    }
    /* passo sem prazo (STANDBY, TRANSIT, ...) com entrada normal -> dispensada */
    if (s >= 0 && s < NUM_EST && normal(t_in, t_out) && nao_finito(t_max[s]) == 0 && t_max[s] >= GUARDA_SEM_PRAZO) {
        __ESBMC_assert(guarda_phi8_dispensa(s, t_in, t_out, t_max, NUM_EST, atraso) == 1,
                       "phi8: passo sem prazo (STANDBY/TRANSIT) -> guarda desligada");
    }
    return 0;
}

#elif KIND == 4
int main(void)
{
    int n = nondet_int();
    int states[MAX_N];
    double t_in[MAX_N];
    double t_out[MAX_N];
    double t_max[NUM_EST];
    double atraso = nondet_double();
    int i, k;
    CheckResult c, g;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    for (k = 0; k < NUM_EST; k++) {
        t_max[k] = nondet_double();
    }
    __ESBMC_assume(nao_finito(atraso) == 0 && atraso >= 0.0);                        /* P1 */
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        t_in[i] = tempo_livre();
        t_out[i] = tempo_livre();
        if (i < n) {
            if (states[i] >= 0 && states[i] < NUM_EST) {
                __ESBMC_assume(!(t_max[states[i]] < atraso));                         /* P2 */
            }
            if (normal(t_in[i], t_out[i])) {
                __ESBMC_assume(!(t_out[i] - t_in[i] > GUARDA_SEM_PRAZO));             /* P3 */
            }
        }
    }

    c = check_phi4_duracao_fases(n, states, t_in, t_out, t_max, NUM_EST);
    g = check_phi8_guardado(n, states, t_in, t_out, t_max, NUM_EST, atraso);
    __ESBMC_assert(RES_IGUAIS(g, c), "phi8 guardado == check_phi4_duracao_fases no traco (violado, indice, valor, limite)");
    return 0;
}

#elif KIND == 5
int main(void)
{
    int n = nondet_int();
    int states[MAX_N];
    double t_in[MAX_N];
    double t_out[MAX_N];
    int ini = nondet_int();
    int fim = nondet_int();
    double tc = nondet_double();
    int i;
    CheckResult c, g;

    __ESBMC_assume(n >= 0 && n <= MAX_N);
    for (i = 0; i < MAX_N; i++) {
        states[i] = nondet_int();
        t_in[i] = tempo_livre();
        t_out[i] = tempo_livre();
    }

    c = check_phi5_duracao_ciclo(n, states, t_in, t_out, ini, fim, tc);
    g = check_phi9_guardado(n, states, t_in, t_out, ini, fim, tc);
    if (guarda_phi9(n, states, ini) == 0) {
        __ESBMC_assert(g.violado == 0, "phi9 guardado: guarda desligada (sem ent(P20)) -> nenhuma violacao");
        __ESBMC_assert(c.violado == 0, "phi9: o NUCLEO tambem nao acusa sem ent(P20)");
    }
    __ESBMC_assert(RES_IGUAIS(g, c), "phi9 guardado == check_phi5_duracao_ciclo (todos os campos)");
    return 0;
}
#endif
