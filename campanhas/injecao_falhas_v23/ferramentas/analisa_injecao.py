# -*- coding: utf-8 -*-
"""analisa_injecao.py -- injecao de falhas v23: equivalencia, deteccao pelo MONITOR ONLINE e falsos alarmes no original.

    python -I ferramentas/analisa_injecao.py        (a partir de 04_Resultados/injecao_falhas_v23)

Entradas: logs/<id>/<script>.csv (linhas CF do driver de conformidade, rand_driver.inc), mutantes/manifesto.csv.
Monitor: online_monitor.MonitorOnline do projeto (03_Codigo/rv_monitor, importado SEM alteracao e sem gravar __pycache__),
  que chama as funcoes verificadas do nucleo: guarda.check_phi8_guardado -> monitor_core.check_phi4_duracao_fases (phi8 do artigo,
  prazo por passo), monitor_core.check_transicoes_validas (phi10, relacao de transicao) e guarda.check_phi9_guardado (phi9, prazo
  do trecho P20->P110). O ORACULO DO MODELO (analisa_conformidade.py) NAO e usado.
Parametros (config principal 'rodada'): estrutura da receita Recipe A (config_receita13.json, circuito frontal) com ATIVO e TEMPO de
  cada passo tirados da receita EFETIVA da rodada (linhas CF,REC do ORIGINAL para o mesmo script -- a receita e entrada, igual para
  todos os mutantes), como no teste de conformidade; P20 = 10 s (TON fixo do programa, como FIXOS[20] em analisa_conformidade).
  Sensibilidade: 'recipe_a' = receita 13 pura (sem ajuste a rodada); 'publicada' = config 'rodada' vendo so os passos que duram >= 1 s
  (o que o PC veria pelo DB62).
Eventos: (t0, passo inicial) + uma mudanca de passo por linha CF,TR, + codigo de falha (CF,FL); tick de 0,5 s ate o fim da rodada
  (ultimo instante registrado no log); encerra() no fim.
Equivalente: a sequencia de trocas de passo (t, de, para) das linhas CF,TR e identica a do original nos 10 scripts.
Detectado: em algum ciclo k (k-esimo ciclo do monitor na rodada) o mutante tem uma violacao (prop, passo) que o ciclo k do original,
  com o mesmo script/semente, nao tem. Atraso = instante da deteccao - instante da primeira troca de passo divergente.
  'especifica' = esse par (prop, passo) nunca aparece como alarme em nenhuma rodada do original.
"""
import csv
import glob
import json
import os
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(AQUI)
PROJ = os.path.normpath(os.path.join(R, "..", "..", "03_Codigo", "rv_monitor"))
sys.path.insert(0, PROJ)
import online_monitor as om  # noqa: E402
import plc_model as plc  # noqa: E402

NOME = {"phi4": "φ8", "phi6": "φ10", "phi5": "φ9"}
TICK = 0.5
SCRIPTS = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(R, "_trabalho", "conf", "scripts", "*.txt")))


def le(arq):
    rec, tr, fl, tmax = {}, [], [], 0.0
    for lin in open(arq, encoding="utf-8", errors="replace"):
        c = lin.strip().split(",")
        if len(c) < 3 or c[0] != "CF":
            continue
        if c[1] == "REC":
            rec[c[2]] = (float(c[3]), float(c[4]))
            continue
        t = float(c[2]) / 1000.0
        tmax = max(tmax, t)
        if c[1] == "TR":
            tr.append((t, int(c[3]), int(c[4]), int(float(c[5]))))
        elif c[1] == "FL":
            fl.append((t, int(float(c[4]))))
    return rec, tr, fl, tmax


def params(rec, modo):
    par = om.parametros_da_config("frontal")
    if modo == "recipe_a":
        return par
    for p, (hab, tms) in rec.items():
        f = "P" + str(int(p))
        par.setdefault(f, {})
        par[f]["ativo"] = 1 if hab else 0
        par[f]["tempo"] = tms if f == "P100" else tms / 1000.0
    par["P20"]["tempo"] = 10.0
    return par


def publica(tr, t0, atraso=plc.ATRASO_PUBLICACAO_S):
    """passos com permanencia < atraso nao chegam ao PC; devolve [(t, passo)]"""
    seq = [(t0, tr[0][1])] + [(t, para) for t, _de, para, _f in tr]
    out = []
    for i, (t, p) in enumerate(seq):
        dur = (seq[i + 1][0] - t) if i + 1 < len(seq) else float("inf")
        if dur >= atraso and (not out or out[-1][1] != p):
            out.append((t, p))
    return out


def monitora(tr, fl, tfim, par, publicada=False):
    """-> lista de ciclos [(t_ini, t_fim, [(prop, passo, t_det, detalhe)])]"""
    mon = om.MonitorOnline("frontal", par, t_ciclo_max=plc.t_ciclo_max_analitico(par))
    if not tr:
        return []
    t0 = max(0.0, tr[0][0] - 1.0)
    if publicada:
        ev = [(t, 0, float(p)) for t, p in publica(tr, t0)]
    else:
        ev = [(t0, 0, float(tr[0][1]))] + [(t, 0, float(para)) for t, _de, para, _f in tr]
    ev += [(t, 1, float(c)) for t, c in fl]
    ev.sort()
    agora = t0
    for t, tipo, v in ev:
        while agora + TICK < t:
            agora += TICK
            mon.tick(agora)
        agora = max(agora, t)
        mon.evento(om.Evento(t, "passo" if tipo == 0 else "falha", v))
    while agora + TICK <= tfim:
        agora += TICK
        mon.tick(agora)
    mon.encerra(agora)
    return [(c.t_inicio, c.t_fim, [(v.prop, v.passo, v.t_deteccao, v.detalhe) for v in c.violacoes]) for c in mon.ciclos]


def main():
    man = {r["id"]: r for r in csv.DictReader(open(os.path.join(R, "mutantes", "manifesto.csv"), encoding="utf-8"), delimiter=";")}
    falta = [i for i in man if not os.path.isfile(os.path.join(R, "logs", i, ".ok"))]
    if falta:
        print("AVISO: ainda sem execucao completa (fora desta analise):", " ".join(sorted(falta)))
        man = {i: r for i, r in man.items() if i not in falta}
    ids = ["ORIG"] + sorted(man)
    dados = {}
    for i in ids:
        for s in SCRIPTS:
            arq = os.path.join(R, "logs", i, s + ".csv")
            if not os.path.isfile(arq):
                sys.exit(f"falta {arq}")
            dados[i, s] = le(arq)
    modos = [("rodada", False), ("publicada", True), ("recipe_a", False)]
    mon = {}
    for i in ids:
        for s in SCRIPTS:
            rec_o = dados["ORIG", s][0]
            rec, tr, fl, tfim = dados[i, s]
            for m, pub in modos:
                mon[i, s, m] = monitora(tr, fl, tfim, params(rec_o, "recipe_a" if m == "recipe_a" else "rodada"), pub)
    # falsos alarmes no original
    fa = {m: [] for m, _ in modos}
    for s in SCRIPTS:
        for m, _ in modos:
            for k, (ti, tf, vs) in enumerate(mon["ORIG", s, m]):
                for p, passo, td, det in vs:
                    fa[m].append(dict(script=s, ciclo=k, prop=NOME.get(p, p), passo=passo, t_det=round(td, 2), detalhe=det))
    pares_orig = {m: {(x["prop"], x["passo"]) for x in fa[m]} for m, _ in modos}
    ciclos_orig = {m: sum(len(mon["ORIG", s, m]) for s in SCRIPTS) for m, _ in modos}
    ciclos_orig_alarme = {m: sum(1 for s in SCRIPTS for c in mon["ORIG", s, m] if c[2]) for m, _ in modos}
    arestas_ok = set(plc.arestas_clp("frontal"))
    res = []
    os.makedirs(os.path.join(R, "csv"), exist_ok=True)
    for i in sorted(man):
        linhas = []
        eq_tudo = True
        prim = {m: None for m, _ in modos}
        div_ts, arestas_novas = [], Counter()
        for s in SCRIPTS:
            _r, tr_o, fl_o, _ = dados["ORIG", s]
            _r, tr_m, fl_m, _ = dados[i, s]
            seq_o = [(t, a, b) for t, a, b, _f in tr_o]
            seq_m = [(t, a, b) for t, a, b, _f in tr_m]
            eq = seq_o == seq_m
            eq_tudo &= eq
            tdiv = None
            if not eq:
                j = next((j for j, (x, y) in enumerate(zip(seq_o, seq_m)) if x != y), min(len(seq_o), len(seq_m)))
                # instante em que a divergencia fica observavel: a primeira das duas trocas que deixam de coincidir
                tdiv = min(x[j][0] for x in (seq_o, seq_m) if j < len(x))
                div_ts.append(tdiv)
                for t, a, b in seq_m:
                    if (a, b) not in {(x[1], x[2]) for x in seq_o}:
                        arestas_novas[(a, b)] += 1
            for m, _ in modos:
                co, cm = mon["ORIG", s, m], mon[i, s, m]
                det = None
                for k, (ti, tf, vs) in enumerate(cm):
                    vo = {(p, pa) for p, pa, *_y in (co[k][2] if k < len(co) else [])}
                    for p, pa, td, dd in vs:
                        if (p, pa) not in vo:
                            det = (k, NOME.get(p, p), pa, td, dd)
                            break
                    if det:
                        break
                if det and prim[m] is None:
                    prim[m] = dict(script=s, ciclo=det[0], prop=det[1], passo=det[2], t_det=det[3], detalhe=det[4],
                                   atraso=round(det[3] - tdiv, 2) if tdiv is not None else "",
                                   especifica=(det[1], det[2]) not in pares_orig[m])
                linhas.append(dict(mutante=i, script=s, config=m, equivalente_neste_script=int(eq), trocas_orig=len(seq_o), trocas_mut=len(seq_m),
                                   t_primeira_divergencia_s=round(tdiv, 2) if tdiv is not None else "",
                                   ciclos_orig=len(co), ciclos_mut=len(cm),
                                   alarmes_orig=sum(len(c[2]) for c in co), alarmes_mut=sum(len(c[2]) for c in cm),
                                   detectado=int(det is not None), ciclo_det=det[0] if det else "", condicao=det[1] if det else "",
                                   passo=det[2] if det else "", t_det_s=round(det[3], 2) if det else "",
                                   atraso_s=round(det[3] - tdiv, 2) if (det and tdiv is not None) else "", detalhe=det[4] if det else ""))
        # todas as condicoes que acusaram (config rodada)
        conds = Counter(l["condicao"] for l in linhas if l["config"] == "rodada" and l["detectado"])
        with open(os.path.join(R, "csv", f"{i}.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(linhas)
        so_cod = False
        if eq_tudo:
            so_cod = any([f for *_x, f in dados["ORIG", s][1]] != [f for *_x, f in dados[i, s][1]] or dados["ORIG", s][2] != dados[i, s][2] for s in SCRIPTS)
        ilegais = sorted(a for a in arestas_novas if a not in arestas_ok)
        res.append(dict(id=i, operador=man[i]["operador"], rede=man[i]["rede"], descricao=man[i]["descricao"],
                        equivalente=int(eq_tudo), difere_so_no_codigo_de_falha=int(so_cod),
                        scripts_divergentes=sum(1 for s in SCRIPTS if [(t, a, b) for t, a, b, _ in dados["ORIG", s][1]] != [(t, a, b) for t, a, b, _ in dados[i, s][1]]),
                        arestas_novas=" ".join(f"{a}->{b}" for a, b in sorted(arestas_novas)), arestas_fora_do_grafo=" ".join(f"{a}->{b}" for a, b in ilegais),
                        **{f"det_{m}": int(prim[m] is not None) for m, _ in modos},
                        cond=prim["rodada"]["prop"] if prim["rodada"] else "", passo_det=prim["rodada"]["passo"] if prim["rodada"] else "",
                        atraso_s=prim["rodada"]["atraso"] if prim["rodada"] else "", especifica=int(prim["rodada"]["especifica"]) if prim["rodada"] else "",
                        script_det=prim["rodada"]["script"] if prim["rodada"] else "", detalhe_det=prim["rodada"]["detalhe"] if prim["rodada"] else "",
                        conds_todas=" ".join(f"{k}:{v}" for k, v in sorted(conds.items())),
                        cond_publicada=prim["publicada"]["prop"] if prim["publicada"] else "", cond_recipe_a=prim["recipe_a"]["prop"] if prim["recipe_a"] else "",
                        baseline_limiares="não: as linhas CF não trazem valores medidos (só passo, código de falha e o rótulo do estímulo SENS)"))
    with open(os.path.join(R, "resultado_por_mutante.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(res)
    with open(os.path.join(R, "falsos_alarmes_original.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["config", "script", "ciclo", "prop", "passo", "t_det", "detalhe"], delimiter=";")
        w.writeheader()
        for m, _ in modos:
            for x in fa[m]:
                w.writerow(dict(config=m, **x))
    json.dump(dict(ciclos_orig=ciclos_orig, ciclos_orig_alarme=ciclos_orig_alarme,
                   alarmes_orig={m: len(fa[m]) for m, _ in modos},
                   pares_orig={m: sorted(f"{a}@P{b}" for a, b in pares_orig[m]) for m, _ in modos},
                   trocas_orig=sum(len(dados["ORIG", s][1]) for s in SCRIPTS), scripts=SCRIPTS),
              open(os.path.join(R, "_resumo_orig.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = len(res)
    eq = sum(r["equivalente"] for r in res)
    d = sum(r["det_rodada"] for r in res)
    print(f"mutantes {n}; equivalentes {eq}; detectados (rodada) {d}; nao detectados nao equivalentes {n - eq - d}")
    for r in res:
        print(r["id"], "EQ" if r["equivalente"] else "  ", "DET" if r["det_rodada"] else "   ", r["cond"], r["passo_det"], r["atraso_s"],
              "esp" if r["especifica"] == 1 else "", r["arestas_novas"][:60])


if __name__ == "__main__":
    main()
