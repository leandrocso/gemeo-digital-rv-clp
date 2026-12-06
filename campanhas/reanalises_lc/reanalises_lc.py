"""Reanálises pedidas pelo Prof. Lucas (revisão LC, 06/12/2026). Roda só localmente; o dump não sai do PC.
Uso: python3 reanalises_lc.py <dump.sql> <pasta do código V32 rv_monitor> <saida.md>"""
import sys, os, collections
import numpy as np
dump, codigo, saida = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, codigo)
import analise_dumps as A
import validar_dados_reais as V
import receita_sql

NOME = {"janela_P20": "janela P20 (φ1)", "phi3": "janela P50 (φ3)", "phi1": "janela P80 (φ5)", "janela_P90": "janela P90 (φ6)",
        "perda_P30": "perda P30 (φ2)", "perda_P60": "perda P60 (φ4)", "phi2": "rótulo 102 (φ7)", "phi5": "tempo de ciclo (φ9)"}
SEMENTE, REPS = 20261105, 2000
L = []
w = L.append

def wilson(k, n, z=1.959964):
    if n == 0: return (float('nan'),) * 2
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); r = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return ((c - r) / d, (c + r) / d)

def conta(cs, alarme, excluir_invalidos=False):
    tp = fn = fp = tn = 0
    for c in cs:
        if c["cross"] or c["stop"] or (excluir_invalidos and c["invalido"]): continue
        a = alarme(c)
        if c["falha"]: tp += a; fn += not a
        else: fp += a; tn += not a
    return tp, fn, fp, tn

def lim_fixos(c, fechado):
    pv = V.parse_valores_pv(c["valores"]); par = c["par_d"]
    for f in receita_sql.fases_com_janela(par):
        if f in pv:
            v = pv[f]; mn, mx = par[f]["min"], par[f]["max"]
            if not (mn <= v <= mx if fechado else mn <= v < mx): return True
    for f in receita_sql.fases_com_perda_maxima(par):
        if f in pv and pv[f] > par[f]["target"]: return True
    return str(c["idf"]) == str(c["_niv"])

def fmt(tp, fn, fp, tn):
    return f"TP {tp} | FN {fn} | FP {fp} | TN {tn} | detecção {100*tp/(tp+fn):.2f}% | FP {100*fp/(fp+tn):.2f}%"

R = {}
for rec, nome in (("13", "Receita A"), ("39", "Receita B")):
    D = A.carregar(dump, rec)
    cs, _ = A.avaliar_tudo(D)
    for c in cs: c["_niv"] = D["cod_niv"][c["proc"]]
    R[nome] = cs
    w(f"\n## {nome} (receita {rec}): {len(cs)} ciclos avaliados")
    todas = sorted({k for c in cs for k in c["res"]})
    w("Condições presentes: " + ", ".join(NOME.get(k, k) for k in todas))
    w(f"\n- Monitor completo (paradas à parte, inválidos incluídos, como a tabela do artigo): {fmt(*conta(cs, lambda c: bool(c['flags'])))}")
    w(f"- Monitor completo, sem os dados inválidos (matriz do baseline): {fmt(*conta(cs, lambda c: bool(c['flags']), True))}")
    # F7: phi7 à parte
    w(f"- F7, monitor sem φ7 (rótulo 102): {fmt(*conta(cs, lambda c: bool(c['flags'] - {'phi2'})))}")
    n102 = sum(1 for c in cs if 'phi2' in c['flags'])
    n102_mat = sum(1 for c in cs if 'phi2' in c['flags'] and not c['cross'] and not c['stop'])
    w(f"  ciclos com φ7 acionada: {n102}; dentro da matriz TP/FN/FP/TN: {n102_mat}")
    # D5: leave-one-out
    w("\n### D5. Leave-one-out (tira uma condição; paradas à parte; inválidos incluídos)\n")
    w("| condição retirada | TP | FN | FP | TN | detecção | FP |"); w("|---|---|---|---|---|---|---|")
    for k in todas:
        tp, fn, fp, tn = conta(cs, lambda c, k=k: bool(c['flags'] - {k}))
        w(f"| {NOME.get(k,k)} | {tp} | {fn} | {fp} | {tn} | {100*tp/(tp+fn):.2f}% | {100*fp/(fp+tn):.2f}% |")
    w("\n### D5b. Só uma condição (paradas à parte)\n")
    w("| só a condição | TP | FN | FP |"); w("|---|---|---|---|")
    for k in todas:
        tp, fn, fp, tn = conta(cs, lambda c, k=k: k in c['flags'])
        w(f"| {NOME.get(k,k)} | {tp} | {fn} | {fp} |")
    # I5: ablação cumulativa com paradas à parte desde o início
    jan = {"janela_P20", "phi3", "phi1", "janela_P90"}; per = {"perda_P30", "perda_P60"}
    w("\n### I5. Ablação cumulativa com as paradas à parte em todos os níveis (sem re-rotulagem)\n")
    for nv, conj in (("A' janelas + φ7 + φ9", jan | {"phi2", "phi5"}), ("B' A' + perdas (φ2, φ4)", jan | per | {"phi2", "phi5"}), ("D' B' sem φ9", jan | per | {"phi2"})):
        w(f"- {nv}: {fmt(*conta(cs, lambda c, s=conj: bool(c['flags'] & s)))}")
    # I6/I7: baseline aberto e fechado nos mesmos ciclos
    w("\n### I6/I7. Monitor e limiares fixos nos mesmos ciclos (sem inválidos)\n")
    w(f"- monitor: {fmt(*conta(cs, lambda c: bool(c['flags']), True))}")
    w(f"- limiares fixos, MAX aberto (v < MAX): {fmt(*conta(cs, lambda c: lim_fixos(c, False), True))}")
    w(f"- limiares fixos, MAX fechado (v ≤ MAX, como o CLP): {fmt(*conta(cs, lambda c: lim_fixos(c, True), True))}")
    # I15: ciclos com falha e v == MAX
    w("\n### I15. Ciclos com falha (matriz) em que alguma fase gravou exatamente MAX\n")
    lst = []
    for c in cs:
        if c["cross"] or c["stop"] or not c["falha"]: continue
        pv = V.parse_valores_pv(c["valores"]); par = c["par_d"]
        fx = [f for f in receita_sql.fases_com_janela(par) if f in pv and abs(pv[f] - par[f]["max"]) < 1e-9]
        if fx: lst.append((c, fx))
    w(f"total: {len(lst)}")
    def chave_fase(f): return {"P80": "phi1", "P50": "phi3"}.get(f, f"janela_{f}")
    so_essa = outros = nada = 0
    for c, fx in lst:
        outras = c["flags"] - {chave_fase(f) for f in fx}
        if outras: outros += 1
        elif c["flags"]: so_essa += 1
        else: nada += 1
    w(f"- detectados só pela janela no MAX (recuperados pela convenção aberta): {so_essa}")
    w(f"- detectados também por outra condição: {outros}")
    w(f"- não detectados mesmo com a convenção aberta: {nada}")
    cod = collections.Counter(str(c["idf"]) for c, _ in lst)
    w(f"- códigos de falha desses ciclos: {dict(cod)}")

# I4: diferença entre receitas (bootstrap por bloco de revisão, independente por receita)
w("\n## I4. Diferença Receita A − Receita B (bootstrap por bloco de revisão, 2000 reamostragens, sem inválidos)\n")
rng = np.random.default_rng(SEMENTE)
def blocos(cs):
    b = collections.defaultdict(lambda: np.zeros(4))
    for c in cs:
        if c["cross"] or c["stop"] or c["invalido"]: continue
        a = bool(c["flags"]); x = b[c["par"]]
        if c["falha"]: x[0] += 1; x[1] += a
        else: x[2] += 1; x[3] += a
    return np.array(list(b.values()))
MA, MB = blocos(R["Receita A"]), blocos(R["Receita B"])
def reamostra(M):
    n = len(M); cont = np.bincount(rng.integers(0, n, n), minlength=n); s = cont @ M
    return s[1] / s[0], s[3] / s[2]
dd, df = [], []
for _ in range(REPS):
    da, fa = reamostra(MA); db, fb = reamostra(MB); dd.append(da - db); df.append(fa - fb)
ta, tb = MA.sum(0), MB.sum(0)
pt_d = ta[1] / ta[0] - tb[1] / tb[0]; pt_f = ta[3] / ta[2] - tb[3] / tb[2]
icd = np.percentile(dd, [2.5, 97.5]); icf = np.percentile(df, [2.5, 97.5])
w(f"- detecção: A {int(ta[1])}/{int(ta[0])}, B {int(tb[1])}/{int(tb[0])}; diferença {100*pt_d:.2f} pp, IC95 [{100*icd[0]:.2f}; {100*icd[1]:.2f}]")
w(f"- falso positivo: A {int(ta[3])}/{int(ta[2])}, B {int(tb[3])}/{int(tb[2])}; diferença {100*pt_f:.2f} pp, IC95 [{100*icf[0]:.2f}; {100*icf[1]:.2f}]")
w(f"- blocos: A {len(MA)}, B {len(MB)}")
open(saida, "w", encoding="utf-8").write("# Reanálises LC (06/12/2026)\n" + "\n".join(L) + "\n")
print("\n".join(L))
