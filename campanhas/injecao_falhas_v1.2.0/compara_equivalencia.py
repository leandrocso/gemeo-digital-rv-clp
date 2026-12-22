# -*- coding: utf-8 -*-
"""J3: equivalencia automatica. Compara CF,TR e CF,FL de cada mutante com o original, por script.
Uso: python -I compara_equivalencia.py <pasta_j3> <logs_holdout_v2_original> <logs_injecao_v23>
Saidas: <pasta_j3>/equivalencia_j3.md e equivalencia_j3.csv (so ids, contagens e instantes; nenhum valor de processo)."""
import csv, glob, os, sys

def linhas(arq, tipos=("TR", "FL"), completo=False):
    out = []
    try:
        with open(arq, encoding="utf-8", errors="replace") as f:
            for l in f:
                p = l.strip().split(",")
                if len(p) > 2 and p[0] == "CF" and p[1] in tipos:
                    # TR: so (instante, de, para), como na v23; os campos seguintes (falha, maquina ok) entram pela linha FL
                    out.append(tuple(p[1:5]) if p[1] == "TR" and not completo else tuple(p[1:]))
    except FileNotFoundError:
        return None
    return out

def compara(a, b):
    if a is None or b is None:
        return "falta", None
    for k, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return "difere", (k, x, y)
    if len(a) != len(b):
        return "difere", (min(len(a), len(b)), "fim" if len(a) < len(b) else a[len(b)], "fim" if len(b) < len(a) else b[len(a)])
    return "igual", None

def main():
    J, HO, INJ = sys.argv[1:4]
    scripts_ho = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(HO, "*.csv")))
    scripts_fix = ["cob_001", "cob_002", "cob_003", "conf_001", "conf_002", "conf_003"]
    ids = sorted(os.path.basename(d) for d in glob.glob(os.path.join(J, "logs", "*")) if os.path.isdir(d))
    res = []
    # controle: ORIGINAL rodado aqui x logs do hold-out v2
    if "ORIG" in ids:
        ruins = [s for s in scripts_ho if compara(linhas(os.path.join(J, "logs", "ORIG", s + ".csv"), ("TR", "FL", "EV", "REC"), True),
                                                   linhas(os.path.join(HO, s + ".csv"), ("TR", "FL", "EV", "REC"), True))[0] != "igual"]
        print("controle ORIGINAL x hold-out v2:", "OK (32/32 identicos)" if not ruins else f"DIFERE em {ruins}")
    for i in ids:
        if i == "ORIG":
            continue
        dif_fix = [s for s in scripts_fix if compara(linhas(os.path.join(INJ, i, s + ".csv"), ("TR",)), linhas(os.path.join(INJ, "ORIG", s + ".csv"), ("TR",)))[0] != "igual"]
        dif_fix_fl = [s for s in scripts_fix if compara(linhas(os.path.join(INJ, i, s + ".csv"), ("FL",)), linhas(os.path.join(INJ, "ORIG", s + ".csv"), ("FL",)))[0] != "igual"]
        dif_tr_ho, dif_fl_ho, falta, exemplo = [], [], [], ""
        for s in scripts_ho:
            m = os.path.join(J, "logs", i, s + ".csv")
            o = os.path.join(HO, s + ".csv")
            st_tr, d_tr = compara(linhas(m, ("TR",)), linhas(o, ("TR",)))
            st_fl, d_fl = compara(linhas(m, ("FL",)), linhas(o, ("FL",)))
            if "falta" in (st_tr, st_fl):
                falta.append(s); continue
            if st_tr == "difere":
                dif_tr_ho.append(s); exemplo = exemplo or f"{s}: troca {d_tr[0]+1}: original {','.join(d_tr[2]) if d_tr[2]!='fim' else 'fim'} / mutante {','.join(d_tr[1]) if d_tr[1]!='fim' else 'fim'}"
            elif st_fl == "difere":
                dif_fl_ho.append(s); exemplo = exemplo or f"{s}: so codigo de falha difere (evento {d_fl[0]+1})"
        eq = not dif_fix and not dif_tr_ho and not falta
        res.append(dict(id=i, scripts_fixos_divergentes=len(dif_fix), holdout_rodados=len(scripts_ho) - len(falta),
                        holdout_troca_de_passo_diverge=len(dif_tr_ho), holdout_so_codigo_de_falha_diverge=len(dif_fl_ho),
                        equivalente_trocas=int(eq), equivalente_trocas_e_falhas=int(eq and not dif_fl_ho and not dif_fix_fl),
                        scripts_divergentes=" ".join(dif_tr_ho), primeira_divergencia=exemplo))
    with open(os.path.join(J, "equivalencia_j3.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()), delimiter=";"); w.writeheader(); w.writerows(res)
    n_eq = sum(r["equivalente_trocas"] for r in res)
    with open(os.path.join(J, "equivalencia_j3.md"), "w", encoding="utf-8") as f:
        f.write(f"# J3: equivalencia automatica ({len(res)} mutantes antes equivalentes)\n\n")
        f.write(f"Criterio: trocas de passo (instante, de, para) identicas ao original nos 6 scripts fixos e nos {len(scripts_ho)} do hold-out v2.\n\n")
        f.write(f"Continuam equivalentes: **{n_eq} de {len(res)}**; tambem com codigos de falha identicos: {sum(r['equivalente_trocas_e_falhas'] for r in res)}.\n\n")
        f.write("| Id | Fixos div. | Hold-out rodados | Hold-out troca div. | Hold-out so falha div. | Equivalente | Primeira divergencia |\n|---|---:|---:|---:|---:|---|---|\n")
        for r in res:
            f.write(f"| {r['id']} | {r['scripts_fixos_divergentes']} | {r['holdout_rodados']} | {r['holdout_troca_de_passo_diverge']} | {r['holdout_so_codigo_de_falha_diverge']} | {'sim' if r['equivalente_trocas'] else 'NAO'} | {r['primeira_divergencia']} |\n")
    print(f"continuam equivalentes: {n_eq} de {len(res)}")

if __name__ == "__main__":
    main()
