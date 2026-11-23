/*
 * harness_b4.c -- prova SIMBOLICA (ESBMC) dos COMBINADORES do veredito de 4 valores (veredito_b4.c), Fase 2.
 * Entradas nao deterministicas (nondet_*): `violado` (o que o check_* antigo acusou), os sinalizadores do ciclo e o
 * veredito `anterior`. Cada propriedade vale para as TRES classes (safety, guarded_safety, resposta_com_prazo).
 *
 * PROPRIEDADES PROVADAS:
 *   1. O veredito e sempre um dos 4 valores.
 *   2. IRREVOGABILIDADE (um passo): `anterior` VIOL_DEF continua VIOL_DEF; `anterior` OK_DEF continua OK_DEF.
 *   3. IRREVOGABILIDADE (cadeia de 3 passos, entradas livres a cada passo): definitivo no passo 1 permanece
 *      identico nos passos 2 e 3.
 *   4. FIM DE CICLO CONCLUSIVO: com done == 1 o veredito e OK_DEF ou VIOL_DEF.
 *   5. EQUIVALENCIA com o veredito antigo: com done == 1 e `anterior` nao definitivo, (veredito == VIOL_DEF) == violado.
 *   6. Violacao com `anterior` nao definitivo -> VIOL_DEF; so VIOL_DEF vem de violacao.
 *   7. Regras de cada classe com o ciclo em andamento (OK_PRES / guarda falsa mantem o anterior / VIOL_PRES).
 *   8. A conjuncao (minimo) e comutativa, nao maior que nenhum operando, e tem OK_DEF como neutro e VIOL_DEF como absorvente.
 * Vale para QUALQUER combinacao de entradas (nao ha traco aqui; o traco e o harness_b4_traco.c).
 */

#include "veredito_b4.h"

int nondet_int(void);

static int definitivo(int v) { return v == B4_VIOL_DEF || v == B4_OK_DEF; }

/* tipo 0 = safety, 1 = guarded_safety, 2 = resposta_com_prazo; `flag` = guarda (tipo 1) ou resposta devida (tipo 2). */
static int aplica(int tipo, int violado, int flag, int done, int anterior)
{
    if (tipo == 0) {
        return b4_safety(violado, done, anterior);
    }
    if (tipo == 1) {
        return b4_guarded(violado, flag, done, anterior);
    }
    return b4_resposta(violado, flag, done, anterior);
}

static int bool01(void)
{
    int x = nondet_int();
    __ESBMC_assume(x == 0 || x == 1);
    return x;
}

int main(void)
{
    int tipo = nondet_int();
    int violado = bool01();
    int flag = bool01();
    int done = bool01();
    int ant = nondet_int();
    int v;
    int v1, v2, v3;
    int viol2, flag2, done2, viol3, flag3, done3;

    __ESBMC_assume(tipo >= 0 && tipo <= 2);
    __ESBMC_assume(ant >= 0 && ant <= 3);

    v = aplica(tipo, violado, flag, done, ant);

    __ESBMC_assert(v >= 0 && v <= 3, "b4: o veredito e sempre um dos 4 valores");

    /* 2. irrevogabilidade (um passo) */
    if (ant == B4_VIOL_DEF) {
        __ESBMC_assert(v == B4_VIOL_DEF, "b4: irrevogabilidade -- anterior VIOL_DEF continua VIOL_DEF");
    }
    if (ant == B4_OK_DEF) {
        __ESBMC_assert(v == B4_OK_DEF, "b4: irrevogabilidade -- anterior OK_DEF continua OK_DEF");
    }

    /* 4. fim de ciclo conclusivo */
    if (done == 1) {
        __ESBMC_assert(v == B4_OK_DEF || v == B4_VIOL_DEF, "b4: com done == 1 o veredito e OK_DEF ou VIOL_DEF");
    }

    /* 5. equivalencia com o veredito antigo no fim do ciclo (anterior nao definitivo) */
    if (done == 1 && (ant == B4_OK_PRES || ant == B4_VIOL_PRES)) {
        __ESBMC_assert((v == B4_VIOL_DEF) == (violado == 1),
                       "b4: com done == 1, (veredito == VIOL_DEF) equivale a violacao do check antigo");
    }

    /* 6. violacao definitiva */
    if (definitivo(ant) == 0 && violado == 1) {
        __ESBMC_assert(v == B4_VIOL_DEF, "b4: violacao com anterior nao definitivo gera VIOL_DEF");
    }
    if (definitivo(ant) == 0 && violado == 0) {
        __ESBMC_assert(v != B4_VIOL_DEF, "b4: sem violacao o veredito nao e VIOL_DEF");
    }

    /* 7. regras por classe, ciclo em andamento, sem violacao, anterior nao definitivo */
    if (definitivo(ant) == 0 && violado == 0 && done == 0) {
        if (tipo == 0) {
            __ESBMC_assert(v == B4_OK_PRES, "safety: sem violacao e ciclo em andamento -> OK_PRES");
        }
        if (tipo == 1 && flag == 0) {
            __ESBMC_assert(v == ant, "guarded_safety: guarda falsa mantem o veredito anterior");
        }
        if (tipo == 1 && flag == 1) {
            __ESBMC_assert(v == B4_OK_PRES, "guarded_safety: guarda verdadeira, sem violacao -> OK_PRES");
        }
        if (tipo == 2 && flag == 1) {
            __ESBMC_assert(v == B4_VIOL_PRES, "resposta_com_prazo: resposta devida dentro do prazo -> VIOL_PRES");
        }
        if (tipo == 2 && flag == 0) {
            __ESBMC_assert(v == B4_OK_PRES, "resposta_com_prazo: nada devido -> OK_PRES");
        }
    }

    /* 3. irrevogabilidade em cadeia: tres passos, entradas livres em cada um */
    viol2 = bool01(); flag2 = bool01(); done2 = bool01();
    viol3 = bool01(); flag3 = bool01(); done3 = bool01();
    v1 = aplica(tipo, violado, flag, done, ant);
    v2 = aplica(tipo, viol2, flag2, done2, v1);
    v3 = aplica(tipo, viol3, flag3, done3, v2);
    if (v1 == B4_VIOL_DEF) {
        __ESBMC_assert(v2 == B4_VIOL_DEF && v3 == B4_VIOL_DEF, "b4: cadeia -- VIOL_DEF no passo 1 permanece nos passos 2 e 3");
    }
    if (v1 == B4_OK_DEF) {
        __ESBMC_assert(v2 == B4_OK_DEF && v3 == B4_OK_DEF, "b4: cadeia -- OK_DEF no passo 1 permanece nos passos 2 e 3");
    }
    if (v2 == B4_VIOL_DEF) {
        __ESBMC_assert(v3 == B4_VIOL_DEF, "b4: cadeia -- VIOL_DEF no passo 2 permanece no passo 3");
    }
    if (v2 == B4_OK_DEF) {
        __ESBMC_assert(v3 == B4_OK_DEF, "b4: cadeia -- OK_DEF no passo 2 permanece no passo 3");
    }
    /* uma cadeia que COMECA em OK_PRES so chega a VIOL_DEF se algum passo trouxe violacao */
    if (ant == B4_OK_PRES && v3 == B4_VIOL_DEF) {
        __ESBMC_assert(violado == 1 || viol2 == 1 || viol3 == 1, "b4: cadeia -- VIOL_DEF so nasce de uma violacao do check antigo");
    }

    /* 8. conjuncao */
    {
        int a = nondet_int();
        int b = nondet_int();
        int c;
        __ESBMC_assume(a >= 0 && a <= 3);
        __ESBMC_assume(b >= 0 && b <= 3);
        c = b4_conjuncao(a, b);
        __ESBMC_assert(c == b4_conjuncao(b, a), "conjuncao: comutativa");
        __ESBMC_assert(c <= a && c <= b, "conjuncao: nao maior que nenhum operando");
        __ESBMC_assert(c == a || c == b, "conjuncao: e um dos operandos (minimo)");
        __ESBMC_assert(b4_conjuncao(B4_OK_DEF, b) == b, "conjuncao: OK_DEF e o elemento neutro");
        __ESBMC_assert(b4_conjuncao(B4_VIOL_DEF, b) == B4_VIOL_DEF, "conjuncao: VIOL_DEF e absorvente");
    }

    return 0;
}
