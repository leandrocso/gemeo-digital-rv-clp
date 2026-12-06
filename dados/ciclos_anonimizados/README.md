# Anonymized production cycles

Cycles of the two recipes used in the paper (Recipe A: 19,703 cycles; Recipe B: 32,036 cycles), one row per cycle.
Identifiers, dates, product and company names were removed. `cycle_index` is the chronological order within the recipe;
`revision_index` numbers the recipe revisions in order of first use; `circuit` is the filling head (front or rear).

| column | meaning |
|---|---|
| label | 1 if the controller recorded a process fault, 0 otherwise |
| operator_stop, cross_label, invalid_data | cycles counted apart in the paper (Section 6.2) |
| leveling_stop | 1 if the fault code is the leveling stop of the circuit (φ7) |
| test_time_s | recorded test time (s), the proxy used by φ9 in batch |
| Pxx_enabled, Pxx_value | phase enabled in the revision; recorded process value (mbar; loss for P30 and P60) |
| Pxx_min, Pxx_max, Pxx_target, Pxx_time_s | limits and time of the phase in the revision in force |

The database stores no step instants, so φ8 and φ10 cannot be evaluated on these data.
`confere_baseline.py` recomputes the fixed-threshold baseline of Table 6 from these files alone
(Recipe A: TP 864, FN 1, FP 28, TN 18,399; Recipe B: TP 1,328, FN 3, FP 34, TN 30,180).
