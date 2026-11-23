/*
 * sanitizers_driver.c -- item 9a: executa o NUCLEO EM C (c/monitor_core.c, o mesmo que o ESBMC verifica) sob AddressSanitizer + UBSan.
 *
 * Le casos de stdin (um por linha, gerados por tests/test_sanitizers_c.py) e imprime o resultado de cada um. Todo vetor e alocado com o
 * TAMANHO EXATO (n elementos), entao qualquer leitura/escrita alem de n e acusada pelo AddressSanitizer; UBSan acusa overflow de inteiro
 * com sinal, conversao invalida, divisao por zero etc. Compilado com -fno-sanitize-recover: o primeiro achado aborta o programa.
 *
 * Formato (tokens separados por espaco; doubles em texto: nan, inf, -inf ou hexadecimal %a):
 *   J n states.. valor.. idx min max                      -> check_janela_na_fase
 *   P n states.. valor.. idx limite                       -> check_perda_maxima
 *   F id_falha proibido                                   -> check_falha_nao_reportada
 *   Q n states.. t_in.. t_out.. tmax[num]..  num          -> check_phi4_duracao_fases
 *   T n states.. ne edge_from.. edge_to.. inicial         -> check_transicoes_validas
 *   C n states.. t_in.. t_out.. ini fim tmax              -> check_phi5_duracao_ciclo
 *   S n states.. na seq..                                 -> check_phi6_sequencia_ativa
 *   N x                                                   -> nao_finito
 * Saida: "violado indice valor limite" (valor e limite em %a; nan/inf como o printf do sistema) ou "N 0|1".
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "monitor_core.c"

static double ler_d(void) {
    char tok[128];
    if (scanf("%127s", tok) != 1) { fprintf(stderr, "entrada truncada\n"); exit(2); }
    return strtod(tok, NULL);
}
static int ler_i(void) { int v; if (scanf("%d", &v) != 1) { fprintf(stderr, "entrada truncada\n"); exit(2); } return v; }

static int *ints(int n) { int *p = (int *)malloc((size_t)n * sizeof(int)); for (int i = 0; i < n; i++) p[i] = ler_i(); return p; }
static double *dbls(int n) { double *p = (double *)malloc((size_t)n * sizeof(double)); for (int i = 0; i < n; i++) p[i] = ler_d(); return p; }

static void saida(CheckResult r) {
    printf("%d %d %a %a\n", r.violado, r.indice_fase, r.valor_observado, r.limite);
}

int main(void) {
    char op[8];
    while (scanf("%7s", op) == 1) {
        if (op[0] == 'J') {
            int n = ler_i(); int *s = ints(n); double *v = dbls(n); int idx = ler_i(); double mn = ler_d(), mx = ler_d();
            saida(check_janela_na_fase(n, s, v, idx, mn, mx)); free(s); free(v);
        } else if (op[0] == 'P') {
            int n = ler_i(); int *s = ints(n); double *v = dbls(n); int idx = ler_i(); double lim = ler_d();
            saida(check_perda_maxima(n, s, v, idx, lim)); free(s); free(v);
        } else if (op[0] == 'F') {
            int a = ler_i(), b = ler_i();
            saida(check_falha_nao_reportada(a, b));
        } else if (op[0] == 'Q') {
            int n = ler_i(); int *s = ints(n); double *ti = dbls(n); double *to = dbls(n); int num = ler_i();
            double *tm = dbls(num);
            saida(check_phi4_duracao_fases(n, s, ti, to, tm, num)); free(s); free(ti); free(to); free(tm);
        } else if (op[0] == 'T') {
            int n = ler_i(); int *s = ints(n); int ne = ler_i(); int *ef = ints(ne); int *et = ints(ne); int ini = ler_i();
            saida(check_transicoes_validas(n, s, ef, et, ne, ini)); free(s); free(ef); free(et);
        } else if (op[0] == 'C') {
            int n = ler_i(); int *s = ints(n); double *ti = dbls(n); double *to = dbls(n); int a = ler_i(), b = ler_i(); double tm = ler_d();
            saida(check_phi5_duracao_ciclo(n, s, ti, to, a, b, tm)); free(s); free(ti); free(to);
        } else if (op[0] == 'S') {
            int n = ler_i(); int *s = ints(n); int na = ler_i(); int *seq = ints(na);
            saida(check_phi6_sequencia_ativa(n, s, seq, na)); free(s); free(seq);
        } else if (op[0] == 'N') {
            printf("N %d\n", nao_finito(ler_d()));
        } else {
            fprintf(stderr, "operacao desconhecida: %s\n", op); return 2;
        }
    }
    return 0;
}
