/* harness_liveness_indutivo.c -- unbounded proof of the liveness property on the controller model (22/12/2026).
 *
 * modelo_clp.c is included as it is (its main is renamed), except that the harness replaces the P42 counter, which saturates at CLP_TCAP. One scan is run from an ARBITRARY state that satisfies the
 * invariant INV, so the result does not depend on a number of scans K:
 *   BASE  the initial state satisfies INV;
 *   STEP  INV and one scan with free inputs (assumption F1 in P42) give INV again: A1, the agreement between the Buechi monitor
 *         and the tracker, and the verdict therefore hold for every number of scans;
 *   RANK  while the cycle stays open, RANK decreases strictly and is never negative: the cycle cannot stay open for ever, which is
 *         phi_L = G(START -> F(END or ALARM)) on every infinite run of the model.
 * W (assumption F1) is symbolic: 1 <= W <= W_MAX.
 *   -DMUT_IDX=I_Pnn  removes the fault exit of step nn (must fail).   -DSEM_F1  drops F1 (must fail).
 *   -DEMERG=1  adds the 18 emergency exits to P0, with the emergency counted as an alarm;  -DEMERG=2  without the alarm (must fail).
 */
#define main main_original
#include "modelo_clp.c"
#undef main
#ifndef W_MAX
#define W_MAX 100000
#endif
#ifndef EMERG
#define EMERG 0
#endif

static int W;

static int lim(int p) { return p == I_P42 ? W : limite_t(p); }

static int trecho(int p) /* steps in which a cycle can be open without an alarm */
{
    return p == I_P20 || p == I_P30 || p == I_P40 || p == I_P42 || p == I_P50 || p == I_P60 || p == I_P70 || p == I_P72 ||
           p == I_P80 || p == I_P85 || p == I_P90 || p == I_P100;
}

static int ativavel(int p) { return p >= 0 && p < NPASSOS && p != I_P105 && p != I_P106 && p != I_P132; }

static int inv(const EstadoCLP *e, const MonitorBuchi *m, int aberto)
{
    if (!ativavel(e->passo) || e->t < 0 || (e->alarme != 0 && e->alarme != 1) || (aberto != 0 && aberto != 1))
        return 0;
    if (e->t > (e->passo == I_P42 ? W : CLP_TCAP)) /* F1 bounds P42 in every state; scan_clp saturates the others */
        return 0;
    if (aberto && (e->alarme || !trecho(e->passo) || e->t > lim(e->passo)))
        return 0;
    if (e->passo == I_P20 && !e->alarme && !aberto) /* entering P20 opens the cycle */
        return 0;
    return m->S == (aberto ? 3 : 1);
}

/* scans still available until the cycle must close: rest of this step plus every later step of the nominal order */
static int rank(const EstadoCLP *e)
{
    int r = lim(e->passo) - e->t, p;
    for (p = e->passo + 1; p <= I_P100; p++)
        if (trecho(p))
            r += lim(p) + 1;
    return r;
}

int main(void)
{
    EstadoCLP e;
    MonitorBuchi m;
    int aberto, c, f, em, mudou, aberto0, r0;

    W = nondet_int();
    __ESBMC_assume(W >= 1 && W <= W_MAX);
#ifdef BASE
    e.passo = I_P0; e.t = 0; e.alarme = 0;
    mb_init(&m);
    monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    aberto = aberto_prox(0, &e);
    __ESBMC_assert(inv(&e, &m, aberto), "BASE: the initial state satisfies the invariant");
#else
    e.passo = nondet_int(); e.t = nondet_int(); e.alarme = nondet_int();
    aberto = nondet_int();
    mb_init(&m);
    m.S = nondet_int();
    __ESBMC_assume(inv(&e, &m, aberto));
    m.ultima = letra_ini(&e) | (letra_fim(&e) << 1) | (e.alarme << 2); /* last letter seen by the monitor = current step */
    aberto0 = aberto;
    r0 = aberto ? rank(&e) : 0;
    __ESBMC_assert(!aberto || r0 >= 0, "RANK: never negative while the cycle is open");
    c = bin(); f = bin(); em = bin();
#ifndef SEM_F1
    if (e.passo == I_P42 && e.t >= W)
        __ESBMC_assume(c || f);
#endif
#if EMERG
    if (em && e.passo != I_P0) {
        e.passo = I_P0; e.t = 0;
        if (EMERG == 1) e.alarme = 1;
        mudou = 1;
    } else
#endif
    {
        int t0 = e.t;
        mudou = scan_clp(&e, c, f);
        /* scan_clp saturates t at CLP_TCAP; in P42 with W > CLP_TCAP the count must go on */
        if (!mudou && e.passo == I_P42) e.t = t0 + 1;
    }
    if (mudou)
        monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    aberto = aberto_prox(aberto, &e);
    __ESBMC_assert(!aberto || e.t <= lim(e.passo), "A1: no step of an open cycle goes past its deadline");
    __ESBMC_assert(inv(&e, &m, aberto), "STEP: the invariant is preserved");
    __ESBMC_assert(monitor_veredito(&m) == (aberto ? B4_VIOL_PRES : B4_OK_PRES), "verdict: bottom-p iff the cycle is open");
    __ESBMC_assert(!(aberto0 && aberto) || rank(&e) < r0, "RANK: strictly decreases while the cycle stays open");
#endif
    return 0;
}
