/*
 * harness_phi2.c -- prova SIMBOLICA de check_falha_nao_reportada (phi2,
 * REDESENHADA -- ver monitor_core.h/.py). Nao opera sobre o trace, so
 * compara dois inteiros -- e a mais simples das seis, mas ainda assim
 * merece prova formal (nenhuma funcao fica de fora so por ser pequena).
 *
 * Faixa assumida: codigos de ID_FALHA/CODIGO observados em tab_falhas_processo
 * vao de 0 a ~113 (99 entradas catalogadas na receita analisada) -- usamos
 * uma faixa generosa [0, 1000] para nao acoplar a prova ao numero exato de
 * falhas catalogadas hoje (poderiam crescer).
 */

#include "monitor_core.h"

int nondet_int(void);

int main(void)
{
    int id_falha_ciclo = nondet_int();
    int codigo_falha_proibido = nondet_int();
    CheckResult res;

    __ESBMC_assume(id_falha_ciclo >= 0 && id_falha_ciclo <= 1000);
    __ESBMC_assume(codigo_falha_proibido >= 0 && codigo_falha_proibido <= 1000);

    res = check_falha_nao_reportada(id_falha_ciclo, codigo_falha_proibido);
    __ESBMC_assert(res.violado == 0 || res.violado == 1,
                    "check_falha_nao_reportada: violado e exatamente 0 ou 1 (contrato de CheckResult)");

    __ESBMC_assert(res.indice_fase == -1,
                    "phi2: nao ha fase associada -- indice_fase e sempre -1");
    __ESBMC_assert(res.valor_observado == (double)id_falha_ciclo,
                    "phi2: valor_observado reflete o ID_FALHA recebido");
    __ESBMC_assert(res.limite == (double)codigo_falha_proibido,
                    "phi2: limite reflete o codigo proibido recebido");
    if (id_falha_ciclo == codigo_falha_proibido) {
        __ESBMC_assert(res.violado == 1, "phi2: ID_FALHA == codigo proibido implica violado");
    } else {
        __ESBMC_assert(res.violado == 0, "phi2: ID_FALHA != codigo proibido implica nao violado");
    }

    return 0;
}
