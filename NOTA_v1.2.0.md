# Additions in v1.2.0 (revision r2 of the manuscript, December 2026)

Decision core and proofs (Section 6.3)
- monitor/c/phi8min.c, phi8min.h and harness_phi8min*.c: minimum dwell time (contract, exact boundary, non-finite inputs, index safety) and its eight mutants (-DMUT=1..8).
- monitor/c/harness_phi4_*_k14.c and harness_transicoes_k14e35.c: φ8 with 14 records, online φ10 with 14 records and 35 edges.
- monitor/c/harness_b4_diferencial_fatia.c and harness_lema_phi8_*.c: one-case-at-a-time differential run of φ8 and lemmas tried for the irrevocability of φ8.
- campanhas/provas_v1.2.0/: job lists, runner, resultados.csv and the ESBMC logs of these proofs, inconclusive runs included.

Liveness (Section 6.4)
- monitor/c/harness_liveness_indutivo.c and rodar_indutivo.sh: proof by induction on the step model and its negative controls.
- monitor/spin/: Promela model and runner for the cross-check in Spin.
- monitor/c/logs_v1.2.0/: logs of the inductive proof and of A1 at k = 20 and k = 34.

Fault injection (Section 6.6)
- campanhas/injecao_falhas_v1.2.0/: per-mutant results with φ8min and of the external baseline (inside the controller and from the PC), equivalence rule and its result, margin sensitivity and the Python × C check of φ8min. These scripts read the step logs of the translated program, which are not distributed. The mutants and their diffs are confidential and are not included.

Running example (Section 5.4)
- monitor/exemplo_ciclo_online.py and monitor/c/harness_exemplo.c: runnable with this repository alone. The step instants are synthetic.

Supplement
- suplemento/S6_model_corrections_state_exploration.md (new); S3 has the commands of the new proofs.
