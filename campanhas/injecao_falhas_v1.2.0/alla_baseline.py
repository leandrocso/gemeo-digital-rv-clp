# -*- coding: utf-8 -*-
"""J5 (revisao LC): linha de base EXTERNA no estilo de Alla & Mocanu (ICIT 2026): monitor gerado da estrutura do SFC,
dentro do CLP (ve todo scan), com as regras da taxonomia deles que uma sequencia de passos permite avaliar:
  R1 transicao ilegal / passo pulado / ativacao sem condicao: aresta (de, para) fora do grafo do programa (arestas_clp, sem fecho,
     pois dentro do CLP ate o passo desabilitado atravessado em 10 ms e visto);
  R2 timeout "too long": permanencia > limiar superior;  R3 timeout "too short": permanencia < limiar inferior, so quando o passo
     sai pela aresta nominal e sem codigo de falha (o passo terminou "normalmente" cedo demais).
Limiares (Alla: fornecidos pelo usuario): os mesmos do phi8, tempo esperado x 1,2 + 1 s (superior) e tempo esperado / 1,2 - 1 s
(inferior, so passos que saem pelo fim do temporizador: TIMER_FIXO_S, P72, P20 = 10 s, P30 e P60 da receita).
Mesma regra do aborto em P40 do monitor (entrada com falha: sem limiar). NAO usa o nucleo verificado, phi9 nem o oraculo do modelo.
Deteccao: o mutante dispara um par (regra, passo) que o original nunca dispara nos 6 scripts (criterio "especifico" do monitor).
Uso: python -I alla_baseline.py <pasta injecao_falhas_v23> <pasta 03_Codigo/rv_monitor> <saida>"""
import csv, glob, importlib.util, os, sys
from collections import Counter
sys.dont_write_bytecode = True
INJ, COD, OUT = sys.argv[1:4]
VISTA = sys.argv[4] if len(sys.argv) > 4 else "clp"   # clp = todo scan (dentro do CLP); pc = so passos >= 1 s (fora do CLP)
sys.path.insert(0, COD)
import plc_model as plc
SCRIPTS = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(INJ, "_trabalho", "conf", "scripts", "*.txt")))
GRAFO = plc.arestas_clp("frontal", com_emergencia=True)
SAI_POR_TIMER = set(plc.TIMER_FIXO_S) | {72, 20, 30, 60}

def le(arq):
    rec, tr = {}, []
    for lin in open(arq, encoding="utf-8", errors="replace"):
        c = lin.strip().split(",")
        if len(c) < 3 or c[0] != "CF":
            continue
        if c[1] == "REC":
            rec[c[2]] = (float(c[3]), float(c[4]))
        elif c[1] == "TR":
            tr.append((float(c[2]) / 1000.0, int(c[3]), int(c[4]), int(float(c[5]))))
    return rec, tr

def params(rec):
    par = {}
    for p, (hab, tms) in rec.items():
        f = "P" + str(int(p))
        par[f] = dict(ativo=1 if hab else 0, tempo=tms if f == "P100" else tms / 1000.0)
    par.setdefault("P20", {})["tempo"] = 10.0
    return par

def publica(tr, s_min=1.0):
    """vista do PC: passos com permanencia < s_min somem; a troca seguinte sai do ultimo passo visivel"""
    out = []
    for j, (t, de, para, f) in enumerate(tr):
        dur = (tr[j + 1][0] - t) if j + 1 < len(tr) else float("inf")
        if dur < s_min:
            continue
        de2 = out[-1][2] if out else de
        if de2 != para:
            out.append((t, de2, para, f))
    return out

def alarmes(tr, par):
    out = []
    if not tr:
        return out
    G = GRAFO
    if VISTA == "pc":
        tr = publica(tr)
        G = set(plc.arestas_observaveis("frontal", par))
    cod_entrada = {}
    for j, (t, de, para, f) in enumerate(tr):
        if (de, para) not in G:
            out.append(("R1", para, t))
        if j > 0:
            t_ent, f_ent = tr[j - 1][0], tr[j - 1][3]
            dur = t - t_ent
            ativo = de not in plc.PASSOS_DE_RECEITA or par.get(f"P{de}", {}).get("ativo", 1) == 1
            te = plc.tempo_esperado_s(de, par)
            if te is not None and ativo and not (de == 40 and f_ent != 0):
                if dur > te * plc.MARGEM_PHI4 + plc.ATRASO_PUBLICACAO_S:
                    out.append(("R2", de, t))
                elif de in SAI_POR_TIMER and plc.eh_nominal(de, para) and f == 0 and dur < te / plc.MARGEM_PHI4 - plc.ATRASO_PUBLICACAO_S:
                    out.append(("R3", de, t))
    return out

def main():
    man = {r["id"]: r for r in csv.DictReader(open(os.path.join(INJ, "mutantes", "manifesto.csv"), encoding="utf-8"), delimiter=";")}
    ids = ["ORIG"] + sorted(i for i in man if os.path.isfile(os.path.join(INJ, "logs", i, ".ok")))
    al = {}
    for i in ids:
        for s in SCRIPTS:
            rec_o, _ = le(os.path.join(INJ, "logs", "ORIG", s + ".csv"))
            _, tr = le(os.path.join(INJ, "logs", i, s + ".csv"))
            al[i, s] = alarmes(tr, params(rec_o))
    pares_orig = {(r, p) for s in SCRIPTS for r, p, _ in al["ORIG", s]}
    os.makedirs(OUT, exist_ok=True)
    res = []
    for i in ids[1:]:
        novos = sorted({(r, p) for s in SCRIPTS for r, p, _ in al[i, s]} - pares_orig)
        res.append(dict(id=i, operador=man[i]["operador"], det_alla=int(bool(novos)), regras=" ".join(f"{r}@P{p}" for r, p in novos)))
    with open(os.path.join(OUT, "alla_por_mutante.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()), delimiter=";"); w.writeheader(); w.writerows(res)
    fa = Counter(f"{r}@P{p}" for s in SCRIPTS for r, p, _ in al["ORIG", s])
    print("alarmes no original:", sum(fa.values()), dict(fa))
    print("detectados (todos os 50):", sum(r["det_alla"] for r in res))
    for r in res:
        print(r["id"], r["det_alla"], r["regras"])

main()
