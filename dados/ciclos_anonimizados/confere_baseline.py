"""Confere os ciclos anonimizados: refaz a linha de base de limiares fixos (Tabela 6) só a partir do CSV."""
import csv, sys
F = ["P20", "P30", "P50", "P60", "P70", "P80", "P90"]
for nome in "AB":
    tp = fn = fp = tn = 0
    for r in csv.DictReader(open(f"cycles_recipe_{nome}.csv", encoding="utf-8")):
        if r["operator_stop"] == "1" or r["cross_label"] == "1" or r["invalid_data"] == "1": continue
        a = r["leveling_stop"] == "1"
        for f in F:
            v = r[f + "_value"]
            if v == "" or r[f + "_enabled"] != "1": continue
            v = float(v)
            if r[f + "_min"] != "" and r[f + "_max"] != "":
                if not (float(r[f + "_min"]) <= v < float(r[f + "_max"])): a = True
            elif r[f + "_target"] != "" and f in ("P30", "P60"):
                if v > float(r[f + "_target"]): a = True
        if r["label"] == "1": tp += a; fn += not a
        else: fp += a; tn += not a
    print(nome, "TP", tp, "FN", fn, "FP", fp, "TN", tn)
