# -*- coding: utf-8 -*-
"""
investiga_residuos_negativos.py -- item 6: descreve os residuos NEGATIVOS do modelo do CLP (validar_modelo_clp.py): ciclos cujo
TEMPOTESTE e menor que a duracao prevista pela soma dos temporizadores da receita (residuo = TEMPOTESTE - previsto).
So descreve o que o banco mostra (por grupo, por ano, por revisao, por rotulo); nao atribui causa.

Uso: python investiga_residuos_negativos.py --sql dump_sintetico.sql [--limite -15] [--saida resultados]
"""
from __future__ import annotations

import argparse
import collections
import os
import statistics

import analise_dumps as A
import validar_modelo_clp as M


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--limite", type=float, default=-15.0, help="residuo (s) abaixo do qual o ciclo e listado como 'muito negativo'")
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    D = A.carregar(args.sql, args.id_receita)
    out, _ = A.avaliar_tudo(D)
    linhas = []
    for c in out:
        if c["cross"]:
            continue
        par = c["par_d"]
        if not c["falha"]:
            grupo, prev = "aprovado", M.previsto_aprovado(par)
        else:
            cod = D["falhas"].get(c["idf"], {}).get("codigo")
            if cod not in M._COD_PASSO:
                continue
            grupo, prev = f"falha cod {cod}", M.previsto_falha(par, M._COD_PASSO[cod])
        linhas.append(dict(c, grupo=grupo, previsto=prev, resid=c["tt"] - prev))
    L = [f"# Resíduos negativos do modelo do CLP — receita {args.id_receita} ({os.path.basename(args.sql)})", "",
         "Resíduo = TEMPOTESTE − duração prevista (soma dos temporizadores da revisão do ciclo). Só descrição; nenhuma causa é atribuída.", ""]
    aprov = [c for c in linhas if c["grupo"] == "aprovado" and not c["invalido"]]
    res = sorted(c["resid"] for c in aprov)
    L += [f"Ciclos aprovados (sem DADO_INVALIDO): n = {len(res)}; mediana {statistics.median(res):.1f} s; p1 {res[int(0.01*len(res))]:.1f}; p10 {res[int(0.10*len(res))]:.1f}; "
          f"p90 {res[int(0.90*len(res))]:.1f}; mínimo {res[0]:.1f}; máximo {res[-1]:.1f}.", ""]
    for lim in (-5, -10, -15, -30, -60):
        L.append(f"- resíduo < {lim} s: {sum(1 for r in res if r < lim)} ciclos aprovados ({100*sum(1 for r in res if r < lim)/len(res):.2f}%)")
    L.append("")
    por_ano = collections.Counter(c["dt"][:4] for c in aprov if c["resid"] < args.limite)
    tot_ano = collections.Counter(c["dt"][:4] for c in aprov)
    L += [f"Aprovados com resíduo < {args.limite:g} s, por ano (de todos os aprovados do ano):", "",
          "| ano | muito negativos | aprovados | % |", "|---|---|---|---|"]
    for ano in sorted(tot_ano):
        L.append(f"| {ano} | {por_ano.get(ano, 0)} | {tot_ano[ano]} | {100*por_ano.get(ano,0)/tot_ano[ano]:.2f} |")
    por_proc = collections.Counter(c["proc"] for c in aprov if c["resid"] < args.limite)
    L += ["", f"Por circuito: dianteiro {por_proc.get('1', 0)}, traseiro {por_proc.get('2', 0)}.", ""]
    por_rev = collections.Counter(c["par"] for c in aprov if c["resid"] < args.limite)
    tot_rev = collections.Counter(c["par"] for c in aprov)
    top = [(r, n, tot_rev[r]) for r, n in por_rev.most_common(8)]
    L += ["Revisões (ID_PARAMETRO) com mais ciclos muito negativos: " + "; ".join(f"{r}: {n}/{t}" for r, n, t in top), ""]
    # por fase prevista: P100 em ms?
    L += ["## Revisões com mais ciclos muito negativos: o que a receita dessas revisões tem", "",
          "| revisão | circuito | ciclos aprovados | mediana TEMPOTESTE | previsto | mediana do resíduo | fases ativas (TEMPO em s) |", "|---|---|---|---|---|---|---|"]
    for r, n, t in top[:5]:
        cs = [c for c in aprov if c["par"] == r]
        par = cs[0]["par_d"]
        ativas = {f: par[f].get("tempo") for f in ("P20", "P30", "P50", "P60", "P70", "P80", "P85", "P90", "P100") if par.get(f, {}).get("ativo", 0) == 1}
        L.append(f"| {r} | {'dianteiro' if cs[0]['proc']=='1' else 'traseiro'} | {len(cs)} | {statistics.median(c['tt'] for c in cs):.0f} | {cs[0]['previsto']:.0f} | "
                 f"{statistics.median(c['resid'] for c in cs):.0f} | {', '.join(f'{k} {v}' for k, v in ativas.items())} |")
    L += ["", "Leitura: os resíduos muito negativos se concentram em poucas revisões (a maior parte em 2024), isto é, a soma de temporizadores dessas revisões "
              "supera o tempo gravado na maioria dos ciclos, em vez de ciclos isolados. O banco não diz se alguma fase da receita foi encurtada na prática, se o temporizador é "
              "limite e não duração, ou se a revisão foi trocada sem efeito; essa causa não foi investigada.", ""]
    L += ["## Os 15 aprovados mais negativos", "", "| ID_RESULTADO | circuito | data | TEMPOTESTE | previsto | resíduo | revisão |", "|---|---|---|---|---|---|---|"]
    for c in sorted(aprov, key=lambda c: c["resid"])[:15]:
        L.append(f"| {c['id']} | {A.A_NOME if hasattr(A,'A_NOME') else ('dianteiro' if c['proc']=='1' else 'traseiro')} | {c['dt']} | {c['tt']:.0f} | {c['previsto']:.1f} | {c['resid']:.1f} | {c['par']} |")
    L += ["", "## Falhas (por rótulo): resíduos", "", "| grupo | n | mediana | p10 | p90 | mínimo |", "|---|---|---|---|---|---|"]
    g = collections.defaultdict(list)
    for c in linhas:
        if c["grupo"] != "aprovado" and not c["invalido"]:
            g[c["grupo"]].append(c["resid"])
    for k, v in sorted(g.items()):
        v.sort()
        L.append(f"| {k} | {len(v)} | {statistics.median(v):.1f} | {v[int(0.1*len(v))]:.1f} | {v[int(0.9*len(v))]:.1f} | {v[0]:.1f} |")
    d = os.path.join(args.saida, "dados_invalidos")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "residuos_negativos.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
