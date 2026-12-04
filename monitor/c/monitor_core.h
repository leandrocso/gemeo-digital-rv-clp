/*
 * monitor_core.h -- NUCLEO de verificacao das propriedades formais (phi1..phi6),
 * PORTADO de monitor_core.py (Fase 1) para C (Fase 2), para verificacao com ESBMC.
 *
 * NAO usa a biblioteca padrao C (sem <assert.h>/<stdio.h>/...) de proposito:
 * o release do ESBMC usado neste projeto (8.5.0, build Windows) nao traz os
 * headers de sistema fisicos que o front-end esperaria (`assert.h` etc nao
 * foram encontrados) -- em vez disso usamos os builtins do proprio ESBMC
 * (`__ESBMC_assert`, `__ESBMC_assume`, `nondet_*`) e tipos primitivos puros.
 * Isso tambem mantem o arquivo AUTOCONTIDO, no mesmo espirito do
 * monitor_core.py original.
 *
 * Ver monitor_core.py para o contexto completo (vocabulario de logica
 * temporal, contrato de retorno, mudancas de arquitetura entre versoes). Este
 * arquivo replica o comportamento EXATO da versao Python validada (receita
 * 13 "Recipe A", fronteira de MAX aberta -- ver check_janela_na_fase).
 */

#ifndef MONITOR_CORE_H
#define MONITOR_CORE_H

/* NOTA (v6): alem de phi1..phi6, o nucleo tem check_perda_maxima (P30/P60). */

/* Maior double finito (IEEE 754 binario64) e a guarda de entrada NAO FINITA:
 * NaN (x != x) e +-infinito sao VIOLACAO (fail-safe) em todas as funcoes que leem
 * valores ou timestamps (janela, perda, phi4, phi5). Antes desta guarda, NaN
 * passava por todas as comparacoes e era aceito como "sem violacao". Ver
 * monitor_core.py::nao_finito e harness_naofinito.c (prova). */
#define DBL_MAX_C 1.7976931348623157e308
int nao_finito(double x);

/* Numero de fases conhecidas do automato (ver automaton.py::NUM_PHASES). */
#define NUM_PHASES 13

/* Indices das fases usadas pelas propriedades formais -- tem de bater com
 * automaton.Phase (STANDBY=0, TRANSIT=1, P20=2, P30=3, P50=4, P60=5, P70=6,
 * P80=7, P85=8, P90=9, P100=10, P106=11, PROCESS_END=12). */
#define IDX_STANDBY      0
#define IDX_P20          2
#define IDX_P30          3  /* perda_P30 -- Teste de Pressao */
#define IDX_P50          4  /* phi3 -- Primeiro Vacuo */
#define IDX_P60          5  /* perda_P60 -- Teste de Vacuo */
#define IDX_P80          7  /* phi1 -- Carga */
#define IDX_P100        10  /* Nivelamento -- mantido por documentacao; phi2 NAO usa mais este indice */
#define IDX_PROCESS_END 12

/* Sentinela para "a fase nao registrou saida" (equivalente ao None do Python
 * no vetor de timestamps de saida). */
#define TIMESTAMP_INEXISTENTE (-1.0)

/*
 * Contrato de retorno de toda funcao check_* -- ver monitor_core.py, secao
 * "CONTRATO DE RETORNO", para o significado exato de cada campo (indice_fase
 * pode ser -1/-2/-3 dependendo da funcao; ver docstring do .py e os
 * comentarios abaixo, replicados por funcao).
 */
typedef struct {
    int violado;            /* 0 = satisfeita/nao aplicavel, 1 = violada */
    int indice_fase;        /* posicao no trace, ou marcador especial (-1/-2/-3) */
    double valor_observado; /* valor medido relevante */
    double limite;          /* limiar esperado (o mais proximo cruzado, quando ha dois lados) */
} CheckResult;

/* phi1, phi3, janela_<FASE> -- G(estado = idx_fase -> minimo <= valor < maximo).
 * Fronteira do MAX e ABERTA (valor >= maximo viola) -- confirmado empiricamente
 * contra a receita 13 "Recipe A" (ver monitor_core.py e README). Fronteira do MIN
 * continua FECHADA (valor < minimo viola), por falta de evidencia do contrario. */
CheckResult check_janela_na_fase(int n, const int *states, const double *valor,
                                  int idx_fase, double minimo, double maximo);

/* perda_<FASE> (P30 teste de pressao, P60 teste de vacuo) --
 * G(estado = idx_fase -> valor <= limite). `limite` e o TARGET da receita =
 * PERDA MAXIMA tolerada (codigo do CLP: TESTE_PRESSAO = TPR1 - DESEJADO,
 * TESTE_VACUO = TVC1 + DESEJADO) e `valor` e a perda gravada em tab_resultados.
 * Fronteira FECHADA: valor > limite viola; valor == limite satisfaz (igual ao
 * FUNC_IN_RANGE do CLP). Retorno como check_janela_na_fase. Ver monitor_core.py. */
CheckResult check_perda_maxima(int n, const int *states, const double *valor,
                                int idx_fase, double limite);

/* phi2 (REDESENHADA) -- G(ciclo -> ID_FALHA != codigo_falha_nivelamento).
 * Nao opera sobre o trace -- e um fato sobre o ciclo inteiro (ver monitor_core.py). */
CheckResult check_falha_nao_reportada(int id_falha_ciclo, int codigo_falha_proibido);

/* phi4 -- G(entrar(fase_i) -> F<=T_i_max(sair(fase_i))). So validavel contra
 * cenario SINTETICO (tab_resultados nao guarda timestamp por fase -- ver README,
 * "Limitacao confirmada"). t_max_por_fase deve ter `num_estados` posicoes: NUM_PHASES (13) para as
 * fases da receita, NUM_PASSOS (22) para os passos do CLP no monitor online
 * (plc_model.py). Estado fora de [0, num_estados) e divergencia de modelo. */
CheckResult check_phi4_duracao_fases(int n, const int *states, const double *t_in,
                                      const double *t_out, const double *t_max_por_fase,
                                      int num_estados);

/* phi6 (v7, ONLINE) -- relacao de transicao: todo par de passos consecutivos
 * (states[i-1], states[i]) deve ser uma das `num_edges` arestas (edge_from[k] ->
 * edge_to[k]) do grafo do CLP (plc_model.py), e, se inicial >= 0, states[0] deve
 * ser `inicial`. Retorno: par invalido em i>=1 -> (1, i, states[i], states[i-1]);
 * primeiro passo errado -> (1, 0, states[0], inicial); valido -> (0, -1, 0, 0).
 * O fluxo nominal E o aborto (P40 -> P100/P110) sao arestas legitimas. */
CheckResult check_transicoes_validas(int n, const int *states, const int *edge_from,
                                      const int *edge_to, int num_edges, int inicial);

/* phi5 -- G(entrar(P20) -> F<=T_ciclo_max(entrar(PROCESS_END))), restrita ao
 * trecho automatizado (ver monitor_core.py sobre por que nao comeca em STANDBY). */
CheckResult check_phi5_duracao_ciclo(int n, const int *states, const double *t_in,
                                      const double *t_out, int idx_fase_inicio,
                                      int idx_fase_fim, double t_ciclo_max);

/* phi6 -- conformidade da sequencia ativa da receita corrente. Marcadores
 * especiais em indice_fase: -2 = trace curto (travou), -3 = trace longo. */
CheckResult check_phi6_sequencia_ativa(int n, const int *states,
                                        const int *active_sequence, int num_active);

#endif /* MONITOR_CORE_H */
