# Online Resource S6: model corrections, liveness proof and exploration, property breakdown and solver agreement

## S6.1 Model corrections from reading the program (1–4) and from differential testing (5)

Table S6.1 Model corrections from reading the program (1–4) and from differential testing (5)

| # | Finding | Effect on the model |
|:--|:--------|:--------------------|
| 1 | Emergency (machine-OK flag = 0) leads from any step to P0 | +18 transitions |
| 2 | P72 is a fixed 10 s delay that advances to P80 without alarm; code 43 comes from the stop button | P72 is no longer a timeout-mutant candidate |
| 3 | Code 43 (operator stop in P42 and P72) was missing | added to operator interrupts |
| 4 | P120 waits for operator confirmation after its timer | no deadline in φ8 (previously 7 s); no historical result changed |
| 5 | P80 with stopped flow and low window goes to P85 with fault 80 | exit "P85 with alarm" added to P80 |

Apart from these five corrections, reading the program changed the timer class of eight of the 22 steps. The earlier model treated them as a condition with timeout or as a fixed delay. P20, P40, P50, P70, P85 and P90 are among them; they are timed tests, which leave when their timer ends and the window decides the exit, or earlier with an alarm.

**Transition coverage.** The model has 51 transitions for the front circuit. The three campaigns exercised different subsets.

Table S6.1b Transitions not exercised, per campaign

| Campaign | Exercised | Not exercised |
|:--|--:|:--|
| Seeded runs (64) | 43 | 0 → 110; 100 → 40; emergency exits from P50, P70, P72, P85, P90 and P100 |
| First hold-out (32 scripts) | 42 | 0 → 110; 100 → 40; emergency exits from P60, P70, P72, P80, P85, P90 and P100 |
| Second hold-out (32 scripts) | 45 | 0 → 110; emergency exits from P70, P72, P80, P85 and P90 |
| Union of the three | 46 | 0 → 110; emergency exits from P70, P72, P85 and P90 |


## S6.2 State exploration

**State exploration.** The model also exists as a Python module (liveness_clp.py, in the public repository), from which the step graph and the Büchi tables used by the C model are generated; the scan function is written in both languages and checked by the same scenarios. Its explorer visits by breadth-first search every reachable state (step, scans spent in the step, alarm, open-cycle flag) under the four input combinations per scan. It then searches, by depth-first search, for a loop inside the subgraph in which the cycle is open, which is a real violation of φL (the monitor would stay at ⊥p forever). The model is finite, so this exploration has no bound on k. Exhaustive exploration of the 1,328 states confirms that under F1 there is no loop with the cycle open, that each mutant has its loop at the mutated step, and that without F1 the loop is in P42.

The model has the 33 step transitions. The 18 emergency exits to P0 are part of the graph used by φ10 and by the conformance checker (51 transitions), not of this exploration; Section S6.3 adds them.

## S6.3 Unbounded proof of φL by induction

Harness: harness_liveness_indutivo.c, which includes modelo_clp.c as it is, except that the harness replaces the P42 counter, which saturates at 255 scans in the model. W (assumption F1) is symbolic, 1 ≤ W ≤ 100,000. ESBMC 8.5.0, `--unwind 24 --overflow-check --multi-property`. Full command: `esbmc harness_liveness_indutivo.c monitor_buchi.c --unwind 24 --overflow-check --multi-property --z3` (options for the base case and the negative controls: `monitor/c/rodar_indutivo.sh`). Of the 99 properties of the step, five are the written obligations (invariant, A1, verdict, ranking never negative, ranking decreasing) and the rest are checks that ESBMC adds.

Table S6.2 Inductive proof and its negative controls

| Run | Z3 4.13.3 | Bitwuzla 0.9.0 |
|:----|:----------|:---------------|
| Base case (initial state satisfies the invariant) | 26 of 26 proved | 26 of 26 proved |
| Step: invariant preserved, A1, verdict, ranking | 99 of 99 proved, 39.9 s | 98 of 99; the ranking property ran out of memory |
| Step with the 18 emergency exits, emergency = alarm | 99 of 99 proved, 41.2 s | not run on the final harness |
| Step with the 18 emergency exits, no alarm | fails (invariant and ranking) | not run on the final harness |
| Step without F1 | fails (A1 and invariant) | not run on the final harness |
| Nine mutants (P20, P30, P40, P50, P60, P70, P80, P85, P90) | all fail (A1 and invariant), 35 to 49 s each | not run on the final harness |

Direct bounded checks with Bitwuzla: k = 20, 77 properties, 272.5 s; k = 34 (A1 only), 61 properties, 605.3 s. Minimal k at which each mutant violates A1: P20 5, P30 6, P40 7, P50 20, P60 21, P70 22, P85 26, P90 27, P80 33; without F1, the original model violates it at k = 11.

## S6.4 Cross-check in Spin

Model: clp.pml, written by the same authors, separately from the step table of Online Resource S4 and the step classes of Section 6.4. Spin 6.5.2, property [] (start -> <> (end || alarm)). No error for W = 1, 3 and 30 (347 states for W = 3; the abstraction differs from that of S6.2, hence the different count). An acceptance cycle is found without F1 and for each of the nine mutants. With the emergency exits there is no error if the emergency counts as an alarm, and a violation if it does not.

## S6.5 Properties of the decision core

Table S6.3 Properties of the C decision core (ESBMC 8.5.0, Z3)

| Group | Symbolic | Concrete differential |
|:------|------:|------:|
| Per-condition functions (implementation, soundness, completeness) | 345 | 123 |
| Non-finite inputs (NaN, infinity), separate harness | 60 | |
| Four-valued verdict (irrevocability, minimum, verdict per condition) | 306 | 132 |
| Guard (a disabled guard raises no alarm) | 158 | |
| Proofs added after the second mutation round | 25 | |
| *Subtotal at the bounds of Section 6.3 (Windows build)* | *894* | *255* |
| Minimum dwell time, φ8min (Linux build) | 118 | |
| Irrevocability of φ8 (Linux build) | 66 | |
| **Total** | **1,078** | **255** |

The counts include the overflow, bounds, alignment and arithmetic checks that ESBMC adds to the written assertions. For example, harness_janela.c has 10 written assertions and its run reports 37 properties.

## S6.6 Agreement between Z3 and Bitwuzla

Table S6.4 Agreement between Z3 and Bitwuzla (ESBMC 8.5.0, Linux, 900 s per run)

| Set | Both conclusive, same result | Z3 only | Bitwuzla only | Neither | Conflicting |
|:----|---:|---:|---:|---:|---:|
| Proof groups of the decision core (34: 26 symbolic, 8 differential) | 29 | 2 | 0 | 3 | 0 |
| Liveness runs on the controller model (69) | 66 | 0 | 3 | 0 | 0 |
| Hand-written monitor mutants (14) | 13 | 0 | 1 | 0 | 0 |

Run one at a time, the four Bitwuzla failures on the core were killed at the 12 GB container limit after 142 to 222 s.

## S6.7 Margin of φ8

Table S6.5 Fault injection with other margins (six scripts, 41 non-equivalent mutants, 66 cycles of the original program)

| Margin | Mutants detected by the monitor | by φ8 alone | False alarms on the original |
|:------|---:|---:|---:|
| 5% | 26 | 11 | 0 |
| 10% | 26 | 11 | 0 |
| 20% (used) | 26 | 11 | 0 |
| 30% | 26 | 11 | 0 |
| 50% | 24 | 11 | 0 |

## S6.8 Running example with step instants

Script: monitor/exemplo_ciclo_online.py; concrete ESBMC check: monitor/c/harness_exemplo.c. The values are those of anonymized cycle 3993 of Recipe A (rear circuit, revision 45). The step instants are synthetic: each step lasts its expected time.

| Run | φ8 | φ10 | Value conditions |
|:----|:---|:----|:-----------------|
| Expected dwell times | holds | holds | only φ6 fails (P90 = 0.00, MIN = 1) |
| P50 held 30 s beyond its deadline of 145 s | fails in P50 | holds | only φ6 fails |
| P42 straight to P60 | holds | fails at P60 | only φ6 fails |

P100 (leveling) is active, but its time is not in the anonymized data, so it has no deadline in this script. φ8min is applied offline and is not part of this run. In ESBMC the six value verdicts of the C core are the same.
