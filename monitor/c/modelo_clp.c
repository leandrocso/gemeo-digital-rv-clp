/*
 * modelo_clp.c -- Fase 6: LIVENESS no MODELO DO CLP (o grafo de 22 passos com timers e entradas nao deterministicas),
 * com o monitor de Buchi sequencial (monitor_buchi.c) chamado depois de cada troca de passo.
 *
 * Propriedade:  phi = G( INICIO -> F( FIM || ALARME ) )   -- "todo ciclo iniciado termina ou alarma"
 *   INICIO = passo P20 | FIM = passo P110 | ALARME = falha de processo levantada (timeout, limite violado, parada do operador)
 *
 * Modelo (espelho exato de liveness_clp.py::scan; grafo e timers vem de clp_grafo.h, gerado de plc_model.py):
 *   - UM scan do CLP por iteracao do loop principal, desenrolado ate K (um passo no maximo por iteracao).
 *   - Entradas nao deterministicas por scan: `cond_ok` (condicao do passo satisfeita / liberacao) e `falha` (falha ou parada).
 *   - Timers em scans (1 scan = 5 s, abstracao de tempo). Tipos de passo: espera sem timer (P0, P10, P15, P42), timer fixo
 *     (P72, P100, P110, P130, P135), teste cronometrado (P20 P30 P40 P50 P60 P70 P85 P90), condicao com timeout (P80), e espera do operador (P120).
 *   - Toda troca de passo e conferida contra o grafo do CLP (clp_adj): o modelo so anda por arestas de plc_model.py.
 *
 * Provas (-DKIND=...):
 *   1  entradas LIVRES, K scans: (a) o monitor de Buchi concorda com um rastreador independente (q1 <=> ciclo aberto);
 *      (b) o veredito e ⊥p sse o ciclo esta aberto e nunca e definitivo (liveness pura oscila);
 *      (c) A1 "sem ⊥p persistente": com o ciclo aberto, o passo corrente nunca passa do seu prazo sem sair
 *          (e a forma limitada, de safety, de "todo ciclo iniciado termina ou alarma"). Premissa F1: a liberacao do vacuo em P42
 *          chega em ate CLP_W_P42 scans (o CLP nao limita P42); -DSEM_F1 tira a premissa.
 *      -DMUT_IDX=I_Pnn  MUTANTE: retira a transicao timeout->alarme do passo nn (deve ser morto por (c)).
 *   2  CENARIO determinista (-DCEN=0..3, mesmos numeros de liveness_clp.CEN_ID): imprime o veredito no fim de K scans.
 *      Exatamente UMA propriedade "VEREDITO=..." falha: a do veredito obtido.
 *   3  SONDAS de alcancabilidade (entradas livres, K scans): "ALCANCA=..." falha <=> aquele veredito e alcancavel no fim do traco.
 *
 * Compilar:  esbmc modelo_clp.c monitor_buchi.c -DKIND=1 -DK=24 --unwind 26 --multi-property
 * So tipos primitivos e builtins do ESBMC (sem biblioteca padrao), como o resto de c/.
 */

#include "clp_grafo.h"
#include "monitor_buchi.h"

#ifndef KIND
#define KIND 1
#endif
#ifndef K
#define K 24
#endif
#ifndef CEN
#define CEN 0
#endif
#ifndef MUT_IDX
#define MUT_IDX (-1) /* nenhum mutante */
#endif

int nondet_int(void);

typedef struct {
    int passo;   /* indice denso (0..21) */
    int t;       /* scans ja gastos neste passo */
    int alarme;  /* alarme de processo ativo */
} EstadoCLP;

/* UM scan. Devolve 1 se houve troca de passo. */
static int scan_clp(EstadoCLP *e, int cond_ok, int falha)
{
    int p = e->passo;
    int tn = e->t + 1; /* scans neste passo, contando o atual */
    int novo = p;
    int a = e->alarme;

    /* TESTE cronometrado (P20 P30 P40 P50 P60 P70 P85 P90): so sai quando o timer termina; ai a faixa decide (cond_ok = dentro da faixa):
     * dentro -> segue; fora -> falha e aborto. Parada do operador / falha antes do fim do timer sai com alarme.
     * O mutante (-DMUT_IDX=I_Pnn) retira a saida de falha por faixa de UM passo: fora da faixa ele fica preso. */
#define TESTE(OK, DESV, T)                        \
    do {                                          \
        if (falha) {                              \
            novo = (DESV);                        \
            a = 1;                                \
        } else if (tn >= (T)) {                   \
            if (cond_ok)                          \
                novo = (OK);                      \
            else if (p != MUT_IDX) {              \
                novo = (DESV);                    \
                a = 1;                            \
            }                                     \
        }                                         \
    } while (0)

    /* COND (so o P80): segue quando a vazao para; falha ou timer estourado (falha 83) -> desvio com alarme. O mutante retira o timeout. */
#define COND(OK, DESV, T)                         \
    do {                                          \
        if (falha && cond_ok) {                   \
            novo = (OK); /* falha 80: segue ao 85 com alarme */ \
            a = 1;                                \
        } else if (falha) {                       \
            novo = (DESV);                        \
            a = 1;                                \
        } else if (cond_ok) {                     \
            novo = (OK);                          \
        } else if (tn >= (T) && p != MUT_IDX) {   \
            novo = (DESV);                        \
            a = 1;                                \
        }                                         \
    } while (0)

    switch (p) {
    case I_P0:
        if (cond_ok) {
            novo = I_P10;
        } else {
            novo = I_P110;
            a = 1;
        }
        break;
    case I_P10:
        if (cond_ok)
            novo = I_P15;
        break;
    case I_P15:
        if (falha)
            novo = I_P10; /* cancelou no transito (sem alarme) */
        else if (cond_ok)
            novo = I_P20;
        break;
    case I_P20: TESTE(I_P30, I_P40, T_P20); break;
    case I_P30: TESTE(I_P40, I_P40, T_P30); break;
    case I_P40:
        if (falha) {
            novo = I_P100;
            a = 1;
        } else if (a) { /* abortando: espera a pressao cair e vai a 110 */
            if (tn >= T_P40 && cond_ok)
                novo = I_P110;
        } else if (tn >= T_P40) {
            if (cond_ok) {
                novo = I_P42;
            } else if (p != MUT_IDX) {
                novo = I_P100;
                a = 1;
            }
        }
        break;
    case I_P42: /* SEM timer no CLP: so a liberacao (ou o operador) tira daqui */
        if (falha) {
            novo = I_P100;
            a = 1;
        } else if (cond_ok) {
            novo = I_P50;
        }
        break;
    case I_P50: TESTE(I_P60, I_P40, T_P50); break;
    case I_P60: TESTE(I_P70, I_P40, T_P60); break;
    case I_P70: TESTE(I_P72, I_P40, T_P70); break;
    case I_P72: /* atraso fixo de 10 s que AVANCA para o 80, sem alarme; a parada do operador (BPC1, codigo 43) vai ao 100 */
        if (falha) {
            novo = I_P100;
            a = 1;
        } else if (tn >= T_P72) {
            novo = I_P80;
        }
        break;
    case I_P80: COND(I_P85, I_P100, T_P80); break;
    case I_P85: TESTE(I_P90, I_P100, T_P85); break;
    case I_P90: TESTE(I_P100, I_P100, T_P90); break;
    case I_P100: /* atraso fixo que avanca para o 110; a parada do operador (codigo 102) vai ao 40 */
        if (falha) {
            novo = I_P40;
            a = 1;
        } else if (tn >= T_P100) {
            novo = I_P110;
        }
        break;
    case I_P110:
        if (tn >= T_P110)
            novo = I_P120;
        break;
    case I_P120: /* depois do timer espera a confirmacao do operador */
        if (tn >= T_P120 && cond_ok)
            novo = a ? I_P15 : I_P130;
        break;
    case I_P130:
        if (tn >= T_P130)
            novo = I_P135;
        break;
    case I_P135:
        if (tn >= T_P135)
            novo = I_P10;
        break;
    default: /* P105, P106, P132: o CLP nunca os ativa */
        __ESBMC_assert(0, "modelo: passo que o CLP nunca ativa");
        break;
    }
#undef TESTE
#undef COND

    if (novo != p) {
#ifndef SO_A1
        __ESBMC_assert(clp_adj(p, novo) == 1, "modelo: transicao fora do grafo do CLP (plc_model.py)");
#endif
        if (novo == I_P10 || novo == I_P15)
            a = 0; /* novo ciclo: o alarme volta a zero */
        e->passo = novo;
        e->t = 0;
        e->alarme = a;
        return 1;
    }
    e->t = tn < CLP_TCAP ? tn : CLP_TCAP;
    e->alarme = a;
    return 0;
}

static int letra_ini(const EstadoCLP *e) { return e->passo == I_P20; }
static int letra_fim(const EstadoCLP *e) { return e->passo == I_P110; }

/* Rastreador INDEPENDENTE do monitor: aberto' = (!fim && !alm) && (aberto || ini) */
static int aberto_prox(int aberto, const EstadoCLP *e)
{
    return (!letra_fim(e) && !e->alarme && (aberto || letra_ini(e))) ? 1 : 0;
}

/* maior `t` que um passo pode ter DEPOIS de um scan com o ciclo aberto sem estar "preso" (ver liveness_clp.limite_t) */
static int limite_t(int p)
{
    if (p == I_P42)
        return CLP_W_P42;
    switch (p) {
    case I_P20: return T_P20 - 1;
    case I_P30: return T_P30 - 1;
    case I_P40: return T_P40 - 1;
    case I_P50: return T_P50 - 1;
    case I_P60: return T_P60 - 1;
    case I_P70: return T_P70 - 1;
    case I_P72: return T_P72 - 1;
    case I_P80: return T_P80 - 1;
    case I_P85: return T_P85 - 1;
    case I_P90: return T_P90 - 1;
    case I_P100: return T_P100 - 1;
    case I_P110: return T_P110 - 1;
    case I_P120: return T_P120 - 1;
    case I_P130: return T_P130 - 1;
    case I_P135: return T_P135 - 1;
    default: return 0; /* P0, P10, P15 nao podem existir com o ciclo aberto */
    }
}

static int bin(void)
{
    int x = nondet_int();
    __ESBMC_assume(x == 0 || x == 1);
    return x;
}

#if KIND == 1
int main(void)
{
    EstadoCLP e = {I_P0, 0, 0};
    MonitorBuchi m;
    int aberto;
    int i;

    mb_init(&m);
    monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    aberto = aberto_prox(0, &e);

    for (i = 0; i < K; i++) {
        int c = bin();
        int f = bin();
        int alarme_antes = e.alarme;
        int mudou;
#ifndef SEM_F1
        if (e.passo == I_P42 && e.t >= CLP_W_P42)
            __ESBMC_assume(c || f); /* F1: a liberacao chega (ou o operador intervem) em ate W scans */
#endif
        mudou = scan_clp(&e, c, f);
        if (mudou)
            monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
        aberto = aberto_prox(aberto, &e);

#ifndef SO_A1 /* -DSO_A1: so a propriedade A1 (usado nos mutantes: e a que os mata, e fica bem mais barata) */
        __ESBMC_assert(mudou || e.alarme == alarme_antes, "modelo: o alarme so muda junto com a troca de passo");
        __ESBMC_assert(((m.S & 2) != 0) == aberto, "monitor de Buchi == rastreador independente (q1 <=> ciclo aberto)");
        __ESBMC_assert(monitor_veredito(&m) == (aberto ? B4_VIOL_PRES : B4_OK_PRES),
                       "veredito: bottom-p sse ciclo aberto; liveness pura nunca e definitiva");
#endif
        __ESBMC_assert(!aberto || e.t <= limite_t(e.passo),
                       "A1 bottom-p persistente: ciclo aberto e o passo estourou o prazo sem sair e sem alarme");
    }
    return 0;
}
#elif KIND == 2
static void entradas(int passo, int *c, int *f)
{
    int num = CLP_PASSO[passo];
    *c = 1;
    *f = 0;
    if (CEN == 1 && num == 50)
        *c = 0; /* o vacuo da evacuacao termina o timer fora da faixa */
    if (CEN == 2 && num == 42)
        *c = 0; /* a liberacao do vacuo nunca chega */
    if (CEN == 3 && num == 50)
        *f = 1; /* falha de processo na evacuacao */
}

int main(void)
{
    EstadoCLP e = {I_P0, 0, 0};
    MonitorBuchi m;
    int i, v;

    mb_init(&m);
    monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    for (i = 0; i < K; i++) {
        int c, f;
        entradas(e.passo, &c, &f);
        if (scan_clp(&e, c, f))
            monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    }
    v = monitor_veredito(&m);
    __ESBMC_assert(v != B4_OK_PRES, "VEREDITO=TP");
    __ESBMC_assert(v != B4_VIOL_PRES, "VEREDITO=BP");
    __ESBMC_assert(v != B4_OK_DEF, "VEREDITO=T");
    __ESBMC_assert(v != B4_VIOL_DEF, "VEREDITO=B");
    return 0;
}
#else /* KIND == 3 */
int main(void)
{
    EstadoCLP e = {I_P0, 0, 0};
    MonitorBuchi m;
    int i, v;

    mb_init(&m);
    monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    for (i = 0; i < K; i++) {
        int c = bin();
        int f = bin();
#ifndef SEM_F1
        if (e.passo == I_P42 && e.t >= CLP_W_P42)
            __ESBMC_assume(c || f);
#endif
        if (scan_clp(&e, c, f))
            monitor_passo(&m, letra_ini(&e), letra_fim(&e), e.alarme);
    }
    v = monitor_veredito(&m);
    __ESBMC_assert(v != B4_OK_PRES, "ALCANCA=TP");
    __ESBMC_assert(v != B4_VIOL_PRES, "ALCANCA=BP");
    __ESBMC_assert(v != B4_OK_DEF, "ALCANCA=T");
    __ESBMC_assert(v != B4_VIOL_DEF, "ALCANCA=B");
    return 0;
}
#endif
