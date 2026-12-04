# -*- coding: utf-8 -*-
"""analisa_injecao_v25.py -- D4 do parecer v24: REANALISE OFFLINE da injecao de falhas v23 com o monitor corrigido.

Nao roda o CLP de novo. Os logs de troca de passo de cada mutante (logs/<id>/*.csv, gravados pela campanha v23 no Docker)
nao dependem do monitor; so o monitor muda. Por isso esta reanalise leva minutos, sem Docker.

    python -I ferramentas/analisa_injecao_v25.py --variante NOME [opcoes]      (a partir de 04_Resultados/injecao_falhas_v25)

Entradas (somente leitura): ../injecao_falhas_v23/{logs, mutantes/manifesto.csv, _trabalho/conf/scripts}
Saida: resultados/<NOME>/ (csv/, resultado_por_mutante.csv, falsos_alarmes_original.csv, _resumo_orig.json, _config.json)
Nada e gravado em injecao_falhas_v23 nem em 03_Codigo.

Opcoes (o padrao reproduz a v23):
  --p40 atual        prazo de phi8 em P40 = 5 s (TIMER_FIXO_S[40]) x 1,2 + 1 s = 7 s  (v23)
  --p40 condicional  P40 sem prazo de phi8 quando o passo e ENTRADO COM FALHA (codigo != 0 na troca), isto e, no aborto que espera a
                     pressao cair; prazo normal no caminho sem falha. Regra lida no verificador de conformidade
                     (analisa_conformidade.py: 'de == 40 and a_ant' -> "abortando (espera a pressao cair)").
                     Os 9 alarmes phi8@P40 do original v23 sao todos desse caso (entradas com codigo 20, 21 e 50).
  --p40 sem_prazo    P40 sem prazo de phi8 (so o vetor de prazos; o limite de phi9 continua somando os 5 s de P40)
  --p40 <segundos>   outro valor de TIMER_FIXO_S[40] (muda phi8 E o limite de phi9). So use um valor com fonte.
  --min-visivel-inativos S   descarta visitas a passos DESABILITADOS na receita (ATIVO = 0) que duram menos de S segundos antes de
                     entregar o traco ao monitor (o programa atravessa o passo desabilitado em um scan: 10 ms nos logs).
                     0 = desligado (v23). Valor com fonte no codigo: 1,0 s = ATRASO_PUBLICACAO_S (TMR_DV_PASSO_DELAY: o PC nao ve
                     passo que dura menos que isso).
  --props phi4,phi6,phi5   propriedades mantidas (phi4 = phi8 do artigo, phi6 = phi10, phi5 = phi9). 'phi4' sozinho = baseline
                     watchdog (so o temporizador por passo).
  --modos rodada[,publicada,recipe_a]   configuracoes de parametros (padrao: so 'rodada', a principal do artigo)
  --ids A01,B03      so esses mutantes (teste rapido); padrao: todos com .ok
"""
import argparse
import csv
import glob
import importlib.util
import json
import os
import sys
from collections import Counter

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
R25 = os.path.dirname(AQUI)
RIN = os.path.normpath(os.path.join(R25, "..", "injecao_falhas_v23"))

# reaproveita, SEM copiar nem alterar, le/params/publica/monitora da v23 (que importa online_monitor e plc_model do projeto)
_spec = importlib.util.spec_from_file_location("ai23", os.path.join(RIN, "ferramentas", "analisa_injecao.py"))
ai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ai)
om, plc = ai.om, ai.plc
NOME = ai.NOME
SCRIPTS = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(RIN, "_trabalho", "conf", "scripts", "*.txt")))

CFG = dict(p40="atual", min_vis=0.0, props=None)


def aplica_p40(v):
    if v in ("atual", "condicional"):
        return
    if v == "sem_prazo":
        orig = plc.vetor_t_max

        def vetor_sem_p40(parametros, *a, **k):
            vv = orig(parametros, *a, **k)
            vv[plc.IDX[40]] = plc.LIMITE_SEM_PRAZO
            return vv
        plc.vetor_t_max = vetor_sem_p40
        return
    plc.TIMER_FIXO_S[40] = float(v)


def filtra_inativos(tr, par, s_min):
    """remove visitas curtas (< s_min) a passos com ATIVO = 0; a troca seguinte passa a sair do passo anterior"""
    if s_min <= 0 or not tr:
        return tr
    inativo = {int(k[1:]) for k, d in par.items() if k.startswith("P") and k[1:].isdigit() and d.get("ativo") == 0}
    out = []
    for j, (t, de, para, f) in enumerate(tr):
        dur = (tr[j + 1][0] - t) if j + 1 < len(tr) else float("inf")
        if para in inativo and dur < s_min:
            continue                                   # pula a entrada no passo desabilitado
        if out and de in inativo and de != out[-1][2]:
            de = out[-1][2]
        elif not out and de in inativo and j > 0:
            de = tr[0][1]
        out.append((t, de, para, f))
    return out


def monitora_v25(tr, fl, tfim, par, publicada=False):
    tr2 = filtra_inativos(tr, par, CFG["min_vis"])
    ciclos = ai.monitora(tr2, fl, tfim, par, publicada)
    ent40 = [(t, f) for t, _de, para, f in tr2 if para == 40]   # entradas em P40 e o codigo de falha na troca
    out = []
    for ti, tf, vs in ciclos:
        nv = []
        for p, passo, td, det in vs:
            if CFG["props"] is not None and p not in CFG["props"]:
                continue
            if CFG["p40"] == "condicional" and p == "phi4" and passo == 40:
                ant = [f for t, f in ent40 if t <= td]
                if ant and ant[-1] != 0:
                    continue
            nv.append((p, passo, td, det))
        out.append((ti, tf, nv))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", required=True)
    ap.add_argument("--p40", default="atual")
    ap.add_argument("--min-visivel-inativos", type=float, default=0.0)
    ap.add_argument("--props", default="")
    ap.add_argument("--modos", default="rodada")
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    CFG.update(p40=a.p40, min_vis=a.min_visivel_inativos, props=set(a.props.split(",")) if a.props else None)
    aplica_p40(a.p40)
    OUT = os.path.join(R25, "resultados", a.variante)
    os.makedirs(os.path.join(OUT, "csv"), exist_ok=True)
    json.dump(dict(vars(a), t_max_P40_s=plc.vetor_t_max(None)[plc.IDX[40]], scripts=SCRIPTS), open(os.path.join(OUT, "_config.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    man = {r["id"]: r for r in csv.DictReader(open(os.path.join(RIN, "mutantes", "manifesto.csv"), encoding="utf-8"), delimiter=";")}
    man = {i: r for i, r in man.items() if os.path.isfile(os.path.join(RIN, "logs", i, ".ok"))}
    if a.ids:
        man = {i: r for i, r in man.items() if i in set(a.ids.split(","))}
    ids = ["ORIG"] + sorted(man)
    dados = {}
    for i in ids:
        for s in SCRIPTS:
            arq = os.path.join(RIN, "logs", i, s + ".csv")
            if not os.path.isfile(arq):
                sys.exit(f"falta {arq}")
            dados[i, s] = ai.le(arq)
    tab = {"rodada": ("rodada", False), "publicada": ("rodada", True), "recipe_a": ("recipe_a", False)}
    modos = [m for m in a.modos.split(",")]
    mon = {}
    for i in ids:
        for s in SCRIPTS:
            rec_o = dados["ORIG", s][0]
            _rec, tr, fl, tfim = dados[i, s]
            for m in modos:
                cfgp, pub = tab[m]
                mon[i, s, m] = monitora_v25(tr, fl, tfim, ai.params(rec_o, cfgp), pub)
    fa = {m: [] for m in modos}
    for s in SCRIPTS:
        for m in modos:
            for k, (ti, tf, vs) in enumerate(mon["ORIG", s, m]):
                for p, passo, td, det in vs:
                    fa[m].append(dict(script=s, ciclo=k, prop=NOME.get(p, p), passo=passo, t_det=round(td, 2), detalhe=det))
    pares_orig = {m: {(x["prop"], x["passo"]) for x in fa[m]} for m in modos}
    res = []
    for i in sorted(man):
        linhas, prim, eq_tudo = [], {m: None for m in modos}, True
        for s in SCRIPTS:
            seq_o = [(t, x, y) for t, x, y, _f in dados["ORIG", s][1]]
            seq_m = [(t, x, y) for t, x, y, _f in dados[i, s][1]]
            eq = seq_o == seq_m
            eq_tudo &= eq
            tdiv = None
            if not eq:
                j = next((j for j, (x, y) in enumerate(zip(seq_o, seq_m)) if x != y), min(len(seq_o), len(seq_m)))
                tdiv = min(x[j][0] for x in (seq_o, seq_m) if j < len(x))
            for m in modos:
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
                    prim[m] = dict(script=s, prop=det[1], passo=det[2], atraso=round(det[3] - tdiv, 2) if tdiv is not None else "",
                                   especifica=(det[1], det[2]) not in pares_orig[m], detalhe=det[4])
                linhas.append(dict(mutante=i, script=s, config=m, equivalente_neste_script=int(eq), detectado=int(det is not None),
                                   condicao=det[1] if det else "", passo=det[2] if det else "",
                                   atraso_s=round(det[3] - tdiv, 2) if (det and tdiv is not None) else "", detalhe=det[4] if det else ""))
        with open(os.path.join(OUT, "csv", f"{i}.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(linhas)
        pr = prim.get(modos[0])
        res.append(dict(id=i, operador=man[i]["operador"], rede=man[i]["rede"], equivalente=int(eq_tudo),
                        **{f"det_{m}": int(prim[m] is not None) for m in modos},
                        cond=pr["prop"] if pr else "", passo_det=pr["passo"] if pr else "", atraso_s=pr["atraso"] if pr else "",
                        especifica=int(pr["especifica"]) if pr else "", script_det=pr["script"] if pr else "", detalhe_det=pr["detalhe"] if pr else ""))
    with open(os.path.join(OUT, "resultado_por_mutante.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(res)
    with open(os.path.join(OUT, "falsos_alarmes_original.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["config", "script", "ciclo", "prop", "passo", "t_det", "detalhe"], delimiter=";")
        w.writeheader()
        for m in modos:
            for x in fa[m]:
                w.writerow(dict(config=m, **x))
    resumo = dict(variante=a.variante, mutantes=len(res), equivalentes=sum(r["equivalente"] for r in res))
    for m in modos:
        resumo[m] = dict(detectados=sum(r[f"det_{m}"] for r in res),
                         nao_equivalentes=sum(1 - r["equivalente"] for r in res),
                         especificos=sum(1 for r in res if m == modos[0] and r["especifica"] == 1) if m == modos[0] else None,
                         alarmes_original=len(fa[m]),
                         alarmes_original_por_prop=dict(Counter(f'{x["prop"]}@P{x["passo"]}' for x in fa[m])),
                         ciclos_original=sum(len(mon["ORIG", s, m]) for s in SCRIPTS),
                         ciclos_original_com_alarme=sum(1 for s in SCRIPTS for c in mon["ORIG", s, m] if c[2]))
    json.dump(resumo, open(os.path.join(OUT, "_resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    r0 = resumo[modos[0]]
    print(f"[{a.variante}] mutantes {len(res)}, equivalentes {resumo['equivalentes']}, detectados {r0['detectados']}, "
          f"especificos {r0['especificos']}, alarmes no original {r0['alarmes_original']} em {r0['ciclos_original_com_alarme']} de {r0['ciclos_original']} ciclos")


if __name__ == "__main__":
    main()
