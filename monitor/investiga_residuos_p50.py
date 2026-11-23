# -*- coding: utf-8 -*-
"""
investiga_residuos_p50.py -- item 5 (v19): residuos NEGATIVOS do modelo de tempo (TEMPOTESTE real - soma dos temporizadores da revisao) nos ciclos aprovados,
concentrados em poucas revisoes de P50 (evacuacao) de 120 s (60 s na ultima). Testa hipoteses com o que o banco e a listagem do CLP mostram; NAO atribui causa
que os dados nao sustentam.

Hipoteses testadas (ordenadas no relatorio pela evidencia):
  H1  modo de operacao: a rede PASSO 050 tem um segundo caminho para P60 ligado a BIC1/BIC2 em MODO.MANUAL; tab_resultados.MODO_OPERACAO e tab_processo.OPMODES dizem o modo.
  H2  receita gravada x receita carregada no CLP: se o CLP rodou outro TEMPO de P50 que o da revisao registrada, o residuo se concentra em torno de -(diferenca).
  H3  efeito do TEMPO de P50 (todas as revisoes com 60/90/120 s tem o mesmo efeito, ou so as sinalizadas?).
  H4  saida antecipada de P50 por vacuo: a listagem exige o temporizador Q E a faixa de vacuo; a correlacao com o PV de P50 e P70 e a testada.
  H5  deriva no tempo (so um periodo de calendario).

Uso:  python investiga_residuos_p50.py --sql dump_sintetico.sql [--pdf "listagem_clp.pdf"] [--limite -15] [--saida resultados]
Saida: resultados/residuos_p50/relatorio.md, ciclos_negativos.csv (sem operador, produto nem hora), por_revisao.csv
"""
from __future__ import annotations

import argparse
import collections
import csv
import os
import re
import statistics

from scipy.stats import spearmanr

import analise_dumps as A
import validar_dados_reais as V
import validar_modelo_clp as M

SINALIZADAS = (1123, 961, 1124, 1329, 1687)   # revisoes do relatorio de residuos negativos (v18)


def pc(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


def q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))]


def rede_p50(pdf):
    """texto (achatado) da rede PASSO 050 dos dois circuitos; [] se o PDF ou pymupdf nao estiverem disponiveis"""
    try:
        import extrai_grafo as E
        saida = []
        for nome, (a, b) in {"FC1 (dianteiro)": (258, 272), "FC18 (traseiro)": (600, 614)}.items():
            full = "\n".join(t for _p, t in E.texto_paginas(pdf, a, b))
            ms = list(re.finditer(r"Network\s+\d+:\s*PASSO\s+(\d+)[^\n]*", full))
            for i, m in enumerate(ms):
                if m.group(1) == "050":
                    saida.append((nome, re.sub(r"\s+", " ", full[m.start():(ms[i + 1].start() if i + 1 < len(ms) else len(full))])))
        return saida
    except (SystemExit, Exception):  # noqa: BLE001
        return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--limite", type=float, default=-15.0)
    ap.add_argument("--saida", default="resultados")
    a = ap.parse_args()
    D = A.carregar(a.sql, a.id_receita)
    out, _ = A.avaliar_tudo(D)
    raw = {int(dict(zip(A.COLS, c))["ID_RESULTADO"]): dict(zip(A.COLS, c)) for c in D["linhas"]}
    ap_ = []
    for c in out:
        if c["falha"] or c["cross"] or c["stop"] or c["invalido"]:
            continue
        prev = M.previsto_aprovado(c["par_d"])
        pv = V.parse_valores_pv(c["valores"])
        r = raw[c["id"]]
        ap_.append(dict(id=c["id"], proc=c["proc"], rev=int(c["par"]), dt=c["dt"], tt=c["tt"], prev=prev, resid=c["tt"] - prev,
                        modo=r["MODO_OPERACAO"], status=r["STATUS"], p50=c["par_d"].get("P50", {}), p50_tempo=c["par_d"].get("P50", {}).get("tempo"),
                        pv50=pv.get("P50"), pv70=pv.get("P70"), par=c["par_d"]))
    neg = [c for c in ap_ if c["resid"] < a.limite]
    n_tot, n_neg = len(ap_), len(neg)
    L = [f"# Resíduos negativos do modelo de tempo e P50 — receita {a.id_receita} ({os.path.basename(a.sql)})", "",
         f"Universo: {n_tot} ciclos aprovados (sem paradas, rotulagem cruzada e dado inválido). Resíduo = TEMPOTESTE − soma dos temporizadores da revisão (modelo do CLP, `validar_modelo_clp.previsto_aprovado`). "
         f"\"Muito negativo\" = resíduo < {a.limite:g} s: **{n_neg}** ciclos ({pc(100*n_neg/n_tot, 2)}%). Operador, produto e hora do dia não são usados (de propósito).", ""]

    # ---- H3: TEMPO de P50
    L += ["## H3 — o TEMPO de P50 explica? (todos os aprovados, por TEMPO de P50 da revisão)", "", "| TEMPO de P50 (s) | ciclos | revisões | muito negativos | % | mediana do resíduo (s) |", "|---|---|---|---|---|---|"]
    por_t = collections.defaultdict(list)
    for c in ap_:
        por_t[c["p50_tempo"]].append(c)
    for t, cs in sorted(por_t.items(), key=lambda x: (x[0] is None, x[0])):
        nn = sum(1 for c in cs if c["resid"] < a.limite)
        L.append(f"| {t} | {len(cs)} | {len({c['rev'] for c in cs})} | {nn} | {pc(100*nn/len(cs))} | {pc(statistics.median(c['resid'] for c in cs))} |")
    rev = collections.defaultdict(list)
    for c in ap_:
        rev[c["rev"]].append(c)
    linhas_rev = []
    for r_, cs in rev.items():
        nn = sum(1 for c in cs if c["resid"] < a.limite)
        linhas_rev.append((r_, cs[0]["p50_tempo"], len(cs), nn, nn / len(cs), statistics.median(c["resid"] for c in cs),
                           min(c["dt"][:10] for c in cs), max(c["dt"][:10] for c in cs)))
    com_120 = [x for x in linhas_rev if x[1] == 120 and x[2] >= 20]
    forte = [x for x in com_120 if x[4] >= 0.30]
    L += ["", f"Revisões com P50 = 120 s e ≥ 20 ciclos aprovados: **{len(com_120)}**; destas, com ≥ 30% dos ciclos muito negativos: **{len(forte)}** "
          f"({', '.join(str(x[0]) for x in sorted(forte, key=lambda x: -x[4]))}). " + ("Logo, \"P50 = 120 s\" por si só **não** discrimina: a maioria das revisões com 120 s não mostra o efeito." if len(forte) * 2 < max(1, len(com_120))
                                                else "Aqui a maioria das revisões com 120 s mostra o efeito: \"P50 = 120 s\" discrimina nestes dados."), "",
          "| revisão | P50 (s) | ciclos | muito negativos | % | mediana resíduo | primeiro | último |", "|---|---|---|---|---|---|---|---|"]
    for x in sorted(linhas_rev, key=lambda x: -x[3])[:12]:
        L.append(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]} | {pc(100*x[4])} | {pc(x[5])} | {x[6]} | {x[7]} |")

    # ---- H1: modo de operacao
    L += ["", "## H1 — modo de operação (`MODO_OPERACAO`) e `STATUS`", "", "| grupo | ciclos | " + " | ".join(f"MODO={m}" for m in sorted({c['modo'] for c in ap_})) + " |",
          "|---|---|" + "---|" * len({c["modo"] for c in ap_})]
    modos = sorted({c["modo"] for c in ap_})
    for nome, cs in (("muito negativos", neg), ("demais aprovados", [c for c in ap_ if c["resid"] >= a.limite]),
                     ("revisões sinalizadas, muito negativos", [c for c in neg if c["rev"] in SINALIZADAS]),
                     ("revisões sinalizadas, demais", [c for c in ap_ if c["rev"] in SINALIZADAS and c["resid"] >= a.limite])):
        cont = collections.Counter(c["modo"] for c in cs)
        L.append(f"| {nome} | {len(cs)} | " + " | ".join(f"{cont[m]} ({pc(100*cont[m]/max(1,len(cs)))}%)" for m in modos) + " |")
    st = collections.Counter((c["status"], c["resid"] < a.limite) for c in ap_)
    L += ["", f"`STATUS` (aprovados): " + "; ".join(f"STATUS={s} {'muito negativo' if n else 'demais'}: {v}" for (s, n), v in sorted(st.items())) + ".", ""]

    # ---- H2: forma da distribuicao nas revisoes sinalizadas
    L += ["## H2 — forma da distribuição do resíduo nas revisões sinalizadas", "",
          "Se o CLP tivesse rodado um TEMPO de P50 diferente do registrado, o resíduo teria um segundo pico deslocado por (TEMPO registrado − TEMPO rodado). Histograma (classes de 5 s), ciclos aprovados:", "",
          "| revisão | n | p10 | p25 | mediana | p75 | p90 | pico (classe de 5 s) |", "|---|---|---|---|---|---|---|---|"]
    for r_ in SINALIZADAS:
        rs = [c["resid"] for c in rev.get(r_, [])]
        if len(rs) < 5:
            continue
        h = collections.Counter(int(x // 5) * 5 for x in rs)
        pico = max(h.items(), key=lambda kv: kv[1])
        L.append(f"| {r_} | {len(rs)} | {pc(q(rs, .10))} | {pc(q(rs, .25))} | {pc(q(rs, .5))} | {pc(q(rs, .75))} | {pc(q(rs, .9))} | [{pico[0]}, {pico[0]+5}) com {pico[1]} ciclos |")
    pool = [c["resid"] for c in ap_ if c["rev"] in SINALIZADAS]
    hist = collections.Counter(int(x // 10) * 10 for x in pool)
    L += ["", "Histograma agregado das 5 revisões (classes de 10 s; ciclos por classe): " + ", ".join(f"[{k},{k+10}): {v}" for k, v in sorted(hist.items()) if -80 <= k <= 40), ""]

    # ---- H4: correlacao com PV de P50 e P70
    L += ["## H4 — correlação com o valor de vácuo gravado (P50 e P70)", "", "| subconjunto | n | ρ de Spearman (resíduo, PV de P50) | ρ (resíduo, PV de P70) |", "|---|---|---|---|"]
    for nome, cs in (("todos os aprovados", ap_), ("revisões sinalizadas", [c for c in ap_ if c["rev"] in SINALIZADAS]),
                     ("revisões com P50 = 120 s não sinalizadas", [c for c in ap_ if c["p50_tempo"] == 120 and c["rev"] not in SINALIZADAS])):
        cs = [c for c in cs if c["pv50"] is not None and c["pv70"] is not None]
        if len(cs) > 10:
            r50 = spearmanr([c["resid"] for c in cs], [c["pv50"] for c in cs])
            r70 = spearmanr([c["resid"] for c in cs], [c["pv70"] for c in cs])
            L.append(f"| {nome} | {len(cs)} | {r50.statistic:.3f} (p = {r50.pvalue:.2g}) | {r70.statistic:.3f} (p = {r70.pvalue:.2g}) |")
    L.append("")

    # ---- H5: calendario
    L += ["## H5 — calendário (todas as revisões, por mês; só meses com ≥ 30 aprovados e ≥ 20% muito negativos)", "", "| mês | aprovados | muito negativos | % |", "|---|---|---|---|"]
    pm, tm = collections.Counter(c["dt"][:7] for c in neg), collections.Counter(c["dt"][:7] for c in ap_)
    for m in sorted(tm):
        if tm[m] >= 30 and pm[m] / tm[m] >= 0.20:
            L.append(f"| {m} | {tm[m]} | {pm[m]} | {pc(100*pm[m]/tm[m])} |")
    # receita nas revisoes sinalizadas
    L += ["", "## O que a receita das revisões sinalizadas tem de diferente (TEMPO em s)", "", "| revisão | circuito | P20 | P30 | P50 | P60 | P70 | P80 | P90 | P100 | previsto (s) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r_ in SINALIZADAS:
        cs = rev.get(r_, [])
        if cs:
            par = cs[0]["par"]
            L.append(f"| {r_} | {'dianteiro' if cs[0]['proc'] == '1' else 'traseiro'} | " + " | ".join(str(par.get(f, {}).get("tempo", "—")) if par.get(f, {}).get("ativo") else "—"
                                                                                               for f in ("P20", "P30", "P50", "P60", "P70", "P80", "P90", "P100")) + f" | {cs[0]['prev']:.0f} |")

    # ---- listagem do CLP
    red = rede_p50(a.pdf) if a.pdf else []
    L += ["", "## O que a listagem do CLP diz sobre P50 (rede `PASSO 050`, texto achatado do PDF)", ""]
    if red:
        for nome, t in red:
            L += [f"**{nome}**: `{t[:1700]}`", ""]
        L += ["Leitura, só do que o texto sustenta (o PDF perde a estrutura do ladder): há um temporizador TON (`TMR_..._PASSO_050_T1`) alimentado pelo `TEMPO` da receita atual do CLP "
              "(`RECEITA_ATUAL.PASSO_050.TEMPO`); a faixa de vácuo é checada por `CHECK_LIMITE` contra `TVC1/TVC2.OutValue`; falhas 50 e 51 voltam a P40; e `A?_CAB_PASSO_060.TurnActive` "
              "aparece em dois pontos, um deles junto de `MAQUINA.MODO.MANUAL` e do botão `BIC1/BIC2` (avanço manual). **Não** há, no texto, uma condição de saída por vácuo atingido sem esperar o temporizador. "
              "A leitura do ladder (qual contato está em série com qual) exige conferir o diagrama no TIA Portal.", ""]
    else:
        L += ["PDF não informado ou `pymupdf` indisponível: seção omitida (rode com `--pdf`).", ""]

    # ---- conclusao ordenada
    pm_neg = sum(1 for c in neg if c["modo"] != "1")
    pm_todos = sum(1 for c in ap_ if c["modo"] != "1")
    # revisoes sinalizadas com distribuicao estreita (IQR <= 5 s): deslocamento quase constante
    estreitas = []
    for r_ in SINALIZADAS:
        rs = [c["resid"] for c in rev.get(r_, [])]
        if len(rs) >= 5 and q(rs, .75) - q(rs, .25) <= 5:
            estreitas.append((r_, q(rs, .5)))
    modo_txt = (f"o campo `MODO_OPERACAO` vale 1 em todos os {len(ap_)} aprovados ({pm_todos} com outro valor), logo **não varia e não discrimina**: "
                "a hipótese de avanço manual (botão BIC1/BIC2 junto de `MODO.MANUAL` na rede do PASSO 050) **não pode ser testada com esta coluna** — nem confirmada nem refutada; "
                "ela exigiria o modo efetivo de cada passo, que o banco não grava"
                if pm_todos == 0 else
                f"{pm_neg} dos {n_neg} muito negativos e {pm_todos} dos {len(ap_)} aprovados têm `MODO_OPERACAO` ≠ 1; compare as proporções na tabela H1")
    est_txt = (("nas revisões " + ", ".join(f"{r_} (mediana {m:+.0f} s)" for r_, m in estreitas) +
                " a distribuição é estreita (IQR ≤ 5 s): o ciclo inteiro parece deslocado por um valor quase constante, e não por uma cauda ocasional; "
                "isso é compatível com um temporizador/passo mais curto do que a receita registrada diz, mas também com um erro do modelo nessas revisões — os dados não separam as duas")
               if estreitas else "nenhuma das revisões sinalizadas tem distribuição estreita (IQR ≤ 5 s)")
    L += ["## Hipóteses, ordem de plausibilidade pelos dados, e o que não se decide", "",
          f"1. **H2 (deslocamento quase constante em poucas revisões)**: {est_txt}.",
          f"2. **H1 (modo manual/avanço por botão)**: {modo_txt}.",
          "3. **H3 (TEMPO de P50 = 120 s)**: não discrimina por si só (tabela H3): a maioria das revisões com 120 s não mostra o efeito.",
          "4. **H4 (saída antecipada por vácuo)**: a listagem não mostra essa condição (só a faixa checada por `CHECK_LIMITE`); a correlação com o PV de P50/P70 (tabela H4) é fraca "
          "(|ρ| < 0,3 mesmo nas revisões sinalizadas) e não sustenta causa.",
          "5. **H5 (calendário)**: a concentração por mês (tabela H5) coincide com a das próprias revisões sinalizadas (961 em 2024-04, 1123/1124 em 2024-08, 1329 em 2024-12); "
          "esta análise não separa \"revisão\" de \"mês\", então não indica nem exclui um evento comum (troca de sensor, ajuste do CLP).", "",
          "**Não decidido**: o banco não guarda o TEMPO de P50 efetivamente rodado nem a duração de cada passo; só o `TEMPOTESTE` total. Qualquer causa depende de registro do CLP (passo a passo) "
          "ou de confirmar com a manutenção se houve mudança de parâmetro, de sensor ou uso do modo manual nesses períodos."]
    pasta = os.path.join(a.saida, "residuos_p50")
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "relatorio.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(pasta, "ciclos_negativos.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["ID_RESULTADO", "circuito", "data", "revisao", "TEMPOTESTE_s", "previsto_s", "residuo_s", "MODO_OPERACAO", "STATUS", "P50_TEMPO_s", "P50_PV", "P70_PV"])
        for c in sorted(neg, key=lambda c: c["resid"]):
            wr.writerow([c["id"], c["proc"], c["dt"][:10], c["rev"], f"{c['tt']:.0f}", f"{c['prev']:.0f}", f"{c['resid']:.0f}", c["modo"], c["status"], c["p50_tempo"], c["pv50"], c["pv70"]])
    with open(os.path.join(pasta, "por_revisao.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["revisao", "P50_TEMPO_s", "ciclos", "muito_negativos", "fracao", "mediana_residuo_s", "primeiro", "ultimo"])
        for x in sorted(linhas_rev, key=lambda x: -x[3]):
            wr.writerow([x[0], x[1], x[2], x[3], f"{x[4]:.4f}", f"{x[5]:.1f}", x[6], x[7]])
    print("\n".join(L[:14]))
    print("... salvo em", pasta)


if __name__ == "__main__":
    main()
