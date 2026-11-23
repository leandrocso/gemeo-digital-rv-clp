/* monitor_buchi.c -- ver monitor_buchi.h. Espelho em Python: liveness_clp.py::MonitorBuchi.
 * Consulta as tabelas EMPACOTADAS de buchi_tabelas.h (mesmo conteudo dos vetores legiveis; ver o comentario la). */
#include "monitor_buchi.h"
#include "buchi_tabelas.h"

void mb_init(MonitorBuchi *m)
{
    m->S = BUCHI_S0;
    m->ultima = 0;
}

void monitor_passo(MonitorBuchi *m, int ini, int fim, int alm)
{
    int l = (ini ? 1 : 0) | (fim ? 2 : 0) | (alm ? 4 : 0);
    m->S = BUCHI_DELTA_AT(m->S, l);
    m->ultima = l;
}

int monitor_veredito(const MonitorBuchi *m)
{
    if (BUCHI_VAZIO_AT(m->S))
        return B4_OK_DEF;
    if (BUCHI_UNIVERSAL_AT(m->S))
        return B4_VIOL_DEF;
    return BUCHI_STUTTER_AT(m->S, m->ultima) ? B4_VIOL_PRES : B4_OK_PRES;
}
