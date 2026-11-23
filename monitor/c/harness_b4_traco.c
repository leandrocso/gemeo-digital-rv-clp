/*
 * harness_b4_traco.c -- prova SIMBOLICA (ESBMC) do veredito B4 SOBRE O TRACO (Fase 2): as funcoes b4_* chamam o
 * check_* antigo e so interpretam o resultado. Uma condicao por compilacao: -DQUAL=n
 *     1 janela (phi1/3/5/6)   2 perda (phi2/4)   3 phi7   4 phi8 (prazo por passo)   5 phi9 (prazo do ciclo)   6 phi10 (transicoes)
 * Com -DEXT=1 (QUAL 1, 4, 5, 6) a prova e de IRREVOGABILIDADE SOBRE O PREFIXO: se o prefixo ja e VIOL_DEF, qualquer
 * EXTENSAO do traco (um registro a mais, o passo aberto fechando com t_out >= agora) continua VIOL_DEF; em phi9 o mesmo
 * vale para OK_DEF.
 *
 * Faixas: traco de ate MAX_N = 4 registros; estados em [0, NUM_EST); tempos em [0, 1000] s; t_max em [0, 300] s (ou
 * "sem prazo" = B4_LIMITE_SEM_PRAZO); sem --nan-check nos passos com subtracao de double (mesmo motivo do 4a/4b da suite;
 * o nucleo rejeita NaN/infinito antes da subtracao e harness_naofinito.c prova isso com --nan-check).
 *
 * PROPRIEDADES (modo EXT = 0), com `anterior` livre em [0,3]:
 *   - veredito em [0,3]; `anterior` definitivo permanece; done == 1 -> OK_DEF ou VIOL_DEF;
 *   - EQUIVALENCIA: done == 1 e anterior nao definitivo: (veredito == VIOL_DEF) == check antigo violado;
 *   - ciclo em andamento: VIOL_DEF so se o check antigo acusou, e quando acusou (exceto phi9 pendente) e VIOL_DEF;
 *   - regras da classe (OK_PRES; guarda falsa mantem o anterior; VIOL_PRES com resposta devida).
 */

#include "veredito_b4.h"

#ifndef QUAL
#define QUAL 1
#endif
#ifndef EXT
#define EXT 0
#endif

#ifndef MAX_N
#define MAX_N 4
#endif
#define MAX_E 4
#ifndef NUM_EST
#define NUM_EST 8
#endif

int nondet_int(void);
double nondet_double(void);

static int bool01(void)
{
    int x = nondet_int();
    __ESBMC_assume(x == 0 || x == 1);
    return x;
}

static int definitivo(int v) { return v == B4_VIOL_DEF || v == B4_OK_DEF; }

/* Propriedades comuns: `viol` = o check antigo acusou; `pendente_ok` = phi9 (VIOL_PRES e permitido quando viol == 1). */
static void confere(int viol, int v, int done, int ant, int phi9)
{
    __ESBMC_assert(v >= 0 && v <= 3, "b4 traco: o veredito e sempre um dos 4 valores");
    if (ant == B4_VIOL_DEF) {
        __ESBMC_assert(v == B4_VIOL_DEF, "b4 traco: anterior VIOL_DEF permanece VIOL_DEF");
    }
    if (ant == B4_OK_DEF) {
        __ESBMC_assert(v == B4_OK_DEF, "b4 traco: anterior OK_DEF permanece OK_DEF");
    }
    if (done == 1) {
        __ESBMC_assert(v == B4_OK_DEF || v == B4_VIOL_DEF, "b4 traco: com done == 1 o veredito e OK_DEF ou VIOL_DEF");
    }
    if (definitivo(ant) == 0) {
        if (done == 1) {
            __ESBMC_assert((v == B4_VIOL_DEF) == (viol == 1),
                           "b4 traco: com done == 1, (veredito == VIOL_DEF) equivale a violacao do check antigo");
        }
        if (v == B4_VIOL_DEF) {
            __ESBMC_assert(viol == 1, "b4 traco: VIOL_DEF so ocorre se o check antigo acusou violacao");
        }
        if (phi9 == 0 && viol == 1) {
            __ESBMC_assert(v == B4_VIOL_DEF, "b4 traco: violacao do check antigo gera VIOL_DEF (ciclo em andamento)");
        }
    }
}

int main(void)
{
    int done = bool01();
    int ant = nondet_int();
    int v;
    int i;
    __ESBMC_assume(ant >= 0 && ant <= 3);

#if QUAL == 1 || QUAL == 2
    {
        int n = nondet_int();
        int idx_fase = nondet_int();
        int states[MAX_N];
        double valor[MAX_N];
        double minimo = nondet_double();
        double maximo = nondet_double();
        CheckResult r;
        int presente = 0;
        __ESBMC_assume(n >= 0 && n <= MAX_N);
        __ESBMC_assume(idx_fase >= 0 && idx_fase < NUM_EST);
        __ESBMC_assume(minimo >= 0.0 && minimo <= 1000.0 && maximo >= 0.0 && maximo <= 1000.0);
        for (i = 0; i < MAX_N; i++) {
            states[i] = nondet_int();
            __ESBMC_assume(states[i] >= 0 && states[i] < NUM_EST);
            valor[i] = nondet_double();
            __ESBMC_assume(valor[i] >= -100.0 && valor[i] <= 1100.0);
            if (i < n && states[i] == idx_fase) {
                presente = 1;
            }
        }
#if QUAL == 1
        v = b4_janela(n, states, valor, idx_fase, minimo, maximo, done, ant);
        r = check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo);
#else
        v = b4_perda(n, states, valor, idx_fase, minimo, done, ant);
        r = check_perda_maxima(n, states, valor, idx_fase, minimo);
#endif
        confere(r.violado, v, done, ant, 0);
        if (definitivo(ant) == 0 && r.violado == 0 && done == 0) {
            __ESBMC_assert(v == (presente ? B4_OK_PRES : ant),
                           "b4 janela/perda: sem violacao em andamento -> OK_PRES com a fase presente; senao mantem o anterior");
        }
#if EXT && QUAL == 1
        {
            int n1 = nondet_int();
            int e = nondet_int();
            int v1, v2, done2 = bool01();
            __ESBMC_assume(n1 >= 0 && n1 < MAX_N);
            __ESBMC_assume(e == 0 || e == 1);
            v1 = b4_janela(n1, states, valor, idx_fase, minimo, maximo, 0, B4_OK_PRES);
            v2 = b4_janela(n1 + e, states, valor, idx_fase, minimo, maximo, done2, B4_OK_PRES);
            if (v1 == B4_VIOL_DEF) {
                __ESBMC_assert(v2 == B4_VIOL_DEF, "b4 janela: VIOL_DEF no prefixo permanece em qualquer extensao do traco");
            }
        }
#endif
    }
#elif QUAL == 3
    {
        int id = nondet_int();
        int proibido = nondet_int();
        CheckResult r;
        __ESBMC_assume(id >= 0 && id <= 1000 && proibido >= 0 && proibido <= 1000);
        v = b4_phi7(id, proibido, done, ant);
        r = check_falha_nao_reportada(id, proibido);
        confere(r.violado, v, done, ant, 0);
        if (definitivo(ant) == 0 && r.violado == 0 && done == 0) {
            __ESBMC_assert(v == B4_OK_PRES, "b4 phi7: sem violacao e ciclo em andamento -> OK_PRES");
        }
    }
#elif QUAL == 4
    {
        int n = nondet_int();
        int num_estados = nondet_int();
        int aberto = bool01();
        int states[MAX_N];
        double t_in[MAX_N];
        double t_out[MAX_N];
        double t_max[NUM_EST];
        CheckResult r;
        __ESBMC_assume(n >= 0 && n <= MAX_N);
        __ESBMC_assume(num_estados >= 1 && num_estados <= NUM_EST);
        for (i = 0; i < NUM_EST; i++) {
            t_max[i] = nondet_double();
            __ESBMC_assume(t_max[i] == B4_LIMITE_SEM_PRAZO || (t_max[i] >= 0.0 && t_max[i] <= 300.0));
        }
        for (i = 0; i < MAX_N; i++) {
            states[i] = nondet_int();                       /* SEM faixa: a guarda de limites do nucleo e parte da prova */
            t_in[i] = nondet_double();
            __ESBMC_assume(t_in[i] >= 0.0 && t_in[i] <= 1000.0);
            t_out[i] = nondet_double();
#if EXT
            __ESBMC_assume(t_out[i] >= t_in[i] && t_out[i] <= 1000.0);
            __ESBMC_assume(states[i] >= 0 && states[i] < num_estados);
#else
            __ESBMC_assume(t_out[i] == TIMESTAMP_INEXISTENTE || (t_out[i] >= 0.0 && t_out[i] <= 1000.0));
#endif
        }
        v = b4_phi8(n, states, t_in, t_out, t_max, num_estados, aberto, done, ant);
        r = check_phi4_duracao_fases(n, states, t_in, t_out, t_max, num_estados);
        confere(r.violado, v, done, ant, 0);
        if (definitivo(ant) == 0 && done == 0 && r.violado == 0) {
            if (aberto && n > 0 && t_max[states[n - 1]] < B4_LIMITE_SEM_PRAZO) {
                __ESBMC_assert(v == B4_VIOL_PRES, "b4 phi8: passo aberto com prazo, dentro dele -> VIOL_PRES");
            } else {
                __ESBMC_assert(v == B4_OK_PRES, "b4 phi8: sem obrigacao aberta e sem violacao -> OK_PRES");
            }
        }
        if (v == B4_VIOL_PRES) {
            __ESBMC_assert(r.violado == 0 && aberto == 1 && n > 0, "b4 phi8: VIOL_PRES so com passo aberto e sem violacao");
        }
#if EXT
        {
            int n1 = nondet_int();
            int e = nondet_int();
            int ab2 = bool01();
            int done2 = bool01();
            double t_out2[MAX_N];
            int v1, v2;
            __ESBMC_assume(n1 >= 1 && n1 < MAX_N);
            __ESBMC_assume(e == 0 || e == 1);
            for (i = 0; i < MAX_N; i++) {
                t_out2[i] = t_out[i];
            }
            /* prefixo: o ultimo registro esta aberto, com t_out = agora; na extensao ele fecha em t_out2 >= agora */
            t_out2[n1 - 1] = nondet_double();
            __ESBMC_assume(t_out2[n1 - 1] >= t_out[n1 - 1] && t_out2[n1 - 1] <= 1000.0);
            if (e == 1) {
                __ESBMC_assume(t_in[n1] >= t_out2[n1 - 1]);   /* o tempo so cresce: o proximo passo entra depois da saida */
            }
            if (done2 == 1) {
                ab2 = 0;
            }
            v1 = b4_phi8(n1, states, t_in, t_out, t_max, num_estados, 1, 0, B4_OK_PRES);
            v2 = b4_phi8(n1 + e, states, t_in, t_out2, t_max, num_estados, ab2, done2, B4_OK_PRES);
            if (v1 == B4_VIOL_DEF) {
                __ESBMC_assert(v2 == B4_VIOL_DEF, "b4 phi8: VIOL_DEF (prazo estourado) permanece em qualquer extensao do traco");
            }
        }
#endif
    }
#elif QUAL == 5
    {
        int n = nondet_int();
        int ini = nondet_int();
        int fim = nondet_int();
        int states[MAX_N];
        double t_in[MAX_N];
        double t_out[MAX_N];
        double tc = nondet_double();
        CheckResult r;
        __ESBMC_assume(n >= 0 && n <= MAX_N);
        __ESBMC_assume(ini >= 0 && ini < NUM_EST && fim >= 0 && fim < NUM_EST && ini != fim);
        __ESBMC_assume(tc >= 0.0 && tc <= 1000.0);
        for (i = 0; i < MAX_N; i++) {
            states[i] = nondet_int();
            __ESBMC_assume(states[i] >= 0 && states[i] < NUM_EST);
            t_in[i] = nondet_double();
            __ESBMC_assume(t_in[i] >= 0.0 && t_in[i] <= 1000.0);
            t_out[i] = nondet_double();
#if EXT
            __ESBMC_assume(t_out[i] >= t_in[i] && t_out[i] <= 1000.0);
#else
            __ESBMC_assume(t_out[i] == TIMESTAMP_INEXISTENTE || (t_out[i] >= 0.0 && t_out[i] <= 1000.0));
#endif
        }
        v = b4_phi9(n, states, t_in, t_out, ini, fim, tc, done, ant);
        r = check_phi5_duracao_ciclo(n, states, t_in, t_out, ini, fim, tc);
        confere(r.violado, v, done, ant, 1);
        if (definitivo(ant) == 0 && done == 0) {
            if (r.violado == 0 && r.indice_fase >= 0) {
                __ESBMC_assert(v == B4_OK_DEF, "b4 phi9: o fim ocorreu dentro do prazo -> OK_DEF");
            }
            if (v == B4_VIOL_PRES) {
                __ESBMC_assert(r.violado == 1 && r.indice_fase == -1 && r.valor_observado <= r.limite,
                               "b4 phi9: VIOL_PRES so com ciclo sem fim e tempo decorrido dentro do prazo");
            }
            if (r.violado == 1 && r.indice_fase == -1 && r.valor_observado > r.limite) {
                __ESBMC_assert(v == B4_VIOL_DEF, "b4 phi9: ciclo sem fim e prazo estourado -> VIOL_DEF");
            }
        }
#if EXT
        {
            int n1 = nondet_int();
            int e = nondet_int();
            int done2 = bool01();
            double t_out2[MAX_N];
            int v1, v2;
            __ESBMC_assume(n1 >= 1 && n1 < MAX_N);
            __ESBMC_assume(e == 0 || e == 1);
            for (i = 0; i < MAX_N; i++) {
                t_out2[i] = t_out[i];
            }
            t_out2[n1 - 1] = nondet_double();
            __ESBMC_assume(t_out2[n1 - 1] >= t_out[n1 - 1] && t_out2[n1 - 1] <= 1000.0);
            if (e == 1) {
                __ESBMC_assume(t_in[n1] >= t_out2[n1 - 1]);
            }
            v1 = b4_phi9(n1, states, t_in, t_out, ini, fim, tc, 0, B4_OK_PRES);
            v2 = b4_phi9(n1 + e, states, t_in, t_out2, ini, fim, tc, done2, B4_OK_PRES);
            if (v1 == B4_VIOL_DEF) {
                __ESBMC_assert(v2 == B4_VIOL_DEF, "b4 phi9: VIOL_DEF permanece em qualquer extensao do traco");
            }
            if (v1 == B4_OK_DEF) {
                __ESBMC_assert(v2 == B4_OK_DEF, "b4 phi9: OK_DEF permanece em qualquer extensao do traco");
            }
        }
#endif
    }
#elif QUAL == 6
    {
        int n = nondet_int();
        int ne = nondet_int();
        int inicial = nondet_int();
        int states[MAX_N];
        int ef[MAX_E];
        int et[MAX_E];
        int k;
        CheckResult r;
        __ESBMC_assume(n >= 0 && n <= MAX_N);
        __ESBMC_assume(ne >= 0 && ne <= MAX_E);
        __ESBMC_assume(inicial >= -1 && inicial < NUM_EST);
        for (i = 0; i < MAX_N; i++) {
            states[i] = nondet_int();
            __ESBMC_assume(states[i] >= 0 && states[i] < NUM_EST);
        }
        for (k = 0; k < MAX_E; k++) {
            ef[k] = nondet_int();
            __ESBMC_assume(ef[k] >= 0 && ef[k] < NUM_EST);
            et[k] = nondet_int();
            __ESBMC_assume(et[k] >= 0 && et[k] < NUM_EST);
        }
        v = b4_phi10(n, states, ef, et, ne, inicial, done, ant);
        r = check_transicoes_validas(n, states, ef, et, ne, inicial);
        confere(r.violado, v, done, ant, 0);
        if (definitivo(ant) == 0 && r.violado == 0 && done == 0) {
            __ESBMC_assert(v == ((n >= 2) ? B4_OK_PRES : ant),
                           "b4 phi10: sem violacao em andamento -> OK_PRES com ao menos 2 registros; senao mantem o anterior");
        }
#if EXT
        {
            int n1 = nondet_int();
            int e = nondet_int();
            int v1, v2, done2 = bool01();
            __ESBMC_assume(n1 >= 0 && n1 < MAX_N);
            __ESBMC_assume(e == 0 || e == 1);
            v1 = b4_phi10(n1, states, ef, et, ne, inicial, 0, B4_OK_PRES);
            v2 = b4_phi10(n1 + e, states, ef, et, ne, inicial, done2, B4_OK_PRES);
            if (v1 == B4_VIOL_DEF) {
                __ESBMC_assert(v2 == B4_VIOL_DEF, "b4 phi10: VIOL_DEF no prefixo permanece em qualquer extensao do traco");
            }
        }
#endif
    }
#endif

    return 0;
}
