# S3. Configuração do ESBMC

- Versões: ESBMC 8.5.0 (Windows, Z3 4.13.3 padrão) e ESBMC 8.5.0 para Linux com Z3 e Bitwuzla (`--z3`, `--bitwuzla`); limite de 900 s por prova.
- Forma de toda execução: `esbmc <harness>.c monitor_core.c --unwind N --overflow-check --nan-check --multi-property`, exceto a de φ8, sem `--nan-check` (o núcleo rejeita valores não finitos antes da subtração).
- Unwinding assertions ligadas; ponto flutuante IEEE 754 de 64 bits (`--floatbv`).
- Núcleo em C: `monitor/c/monitor_core.c` (236 linhas). Scripts: `monitor/c/rodar_verificacao.sh`, `rodar_b4.sh`, `rodar_fase4.sh`, `rodar_guarda.sh`; vivacidade: `monitor/rodar_liveness.py`.
- Escopo: n ≤ MAX_N = 8 registros (6 em φ10 online, com MAX_E = 6 arestas; 12 em φ10S); φ8 com 24 passos distintos.
- Premissas de entrada (`__ESBMC_assume`): PV de −50 a 3.000 mbar e TEMPOTESTE de −1.200 a 4.000 s (observado: −50 a 1.054 mbar e −1.008 a 3.031 s). NaN e infinito: harness próprio (`harness_naofinito.c`, 60 propriedades).
- Resultados de referência: `monitor/c/resultado_*.txt`; k-indução: `monitor/c/resultado_kinducao.txt`.

## Provas acrescentadas na v1.2.0

- φ8min: `esbmc harness_phi8min.c phi8min.c monitor_core.c --unwind 27 --overflow-check --multi-property --z3`; as demais linhas de comando estão em `campanhas/provas_v1.2.0/resultados.csv` (coluna `args`).
- Vivacidade por indução: `esbmc harness_liveness_indutivo.c monitor_buchi.c --unwind 24 --overflow-check --multi-property --z3` (`-DBASE` para o caso base; `-DEMERG=1` ou `2`, `-DSEM_F1` e `-DMUT_IDX=I_Pnn` para os controles). Script: `monitor/c/rodar_indutivo.sh`.
- A1 com limite k: `esbmc modelo_clp.c monitor_buchi.c -DKIND=1 -DK=34 -DSO_A1 --unwind 36 --overflow-check --multi-property --bitwuzla`.
- Exemplo do artigo: `esbmc harness_exemplo.c monitor_core.c --unwind 10 --overflow-check --nan-check --multi-property --z3`.
