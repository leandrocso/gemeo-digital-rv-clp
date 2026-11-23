# -*- coding: utf-8 -*-
"""
relatorios_lote.py -- relatorios novos da validacao em lote (itens 1, 2, 3 e 6 das melhorias). Chamado por
validar_dados_reais.py quando uma das opcoes --com-baselines, --data-corte/--fracao-projeto, --auditoria ou --invalidos e usada;
usa analise_dumps.py (mesmo avaliador do artigo) e baseline_limiares.py. Nada daqui altera o nucleo nem o relatorio legado.

Categorias de ciclo (todas fora do TP/FN/FP/TN, exceto as quatro primeiras):
  concordancia positiva (TP)  controlador reprovou e o monitor alarmou        concordancia negativa (TN)  os dois aprovaram
  discordancia (FN)           controlador reprovou, monitor aprovou           discordancia (FP)           monitor alarmou, controlador aprovou
  PARADA_OPERADOR             codigo "PROCESSO INTERROMPIDO" (operador apertou parar)
  ANOMALIA_ROTULAGEM          ID_FALHA e o codigo 'sem falha' de OUTRO circuito
  DADO_INVALIDO               TEMPOTESTE < 0 ou valor fora das faixas assumidas nas provas (PV -50..3000, TEMPOTESTE -1200..4000)
  ABORTADO_REGISTRADO_APROVADO  subconjunto dos FP: sem falha, algum PV de janela = 0,00 com MIN > 0 e TEMPOTESTE <= p1 do circuito
"""
from __future__ import annotations

import csv
import os
from collections import Counter

import analise_dumps as A
import baseline_limiares as B
import validar_dados_reais as V

NOME = {"1": "dianteiro", "2": "traseiro"}


def _w(path, nome, linhas):
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, nome), "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(linhas) + "\n")


def _csv(path, nome, cabecalho, linhas):
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, nome), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(cabecalho)
        wr.writerows(linhas)


def pc(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def matriz(cs, alarme, paradas_positivas=False, excluir_invalido=True):
    """TP, FN, FP, TN sobre os ciclos `cs`; `alarme(c)` diz se o metodo alarmou. Paradas do operador e rotulagem cruzada ficam
    de fora (paradas entram como positivas se `paradas_positivas`); DADO_INVALIDO fica de fora se `excluir_invalido`."""
    tp = fn = fp = tn = 0
    for c in cs:
        if c["cross"] or (c["stop"] and not paradas_positivas) or (excluir_invalido and c["invalido"]):
            continue
        a = alarme(c)
        if c["falha"]:
            tp += a
            fn += not a
        else:
            fp += a
            tn += not a
    return tp, fn, fp, tn


def metricas(m):
    tp, fn, fp, tn = m
    det = (tp, tp + fn)
    fpr = (fp, fp + tn)
    prec = (tp, tp + fp)
    return det, fpr, prec


def fmt(par):
    k, n = par
    if n == 0:
        return "n/d"
    lo, hi = A.wilson(k, n)
    return f"{pc(100*k/n)}% [{pc(100*lo)}; {pc(100*hi)}] ({k}/{n})"


def linha_matriz(nome, m):
    tp, fn, fp, tn = m
    det, fpr, prec = metricas(m)
    return f"| {nome} | {tp} | {fn} | {fp} | {tn} | {fmt(det)} | {fmt(fpr)} | {fmt(prec)} |"


CAB = "| método | TP | FN | FP | TN | detecção [IC95 Wilson] | falso positivo [IC95] | precisão [IC95] |\n|---|---|---|---|---|---|---|---|"


def alarme_monitor(c):
    return bool(c["flags"])


def preparar(D, args):
    """Avalia duas vezes: legado (phi9 calibrada com todos os ciclos) e com corte (calibracao so no projeto)."""
    corte = args.data_corte or A.data_de_corte(D, args.fracao_projeto if args.fracao_projeto is not None else 0.5)
    legado, cal_leg = A.avaliar_tudo(D)
    out, cal = A.avaliar_tudo(D, corte=corte)
    return corte, legado, cal_leg, out, cal


def baselines(D, corte, legado, out, cal, saida, nome_dump):
    projeto = [c for c in out if c["conjunto"] == "projeto"]
    teste = [c for c in out if c["conjunto"] == "teste"]
    modelo = B.ajustar_spc(projeto)
    niv = D["cod_niv"]

    def a_lim(c):
        return B.veredito_limiares(c["valores"], c["par_d"], c["idf"], niv[c["proc"]])[0]

    def a_spc(c):
        return B.veredito_spc(c["valores"], c["proc"], c["par_d"], modelo)[0]

    L = [f"# Linhas de base ingênuas — receita {D['id_receita']} ({os.path.basename(nome_dump)})", "",
         f"Corte cronológico: **{corte}** (projeto: antes; teste: a partir dessa data). Projeto: {len(projeto)} ciclos; teste: {len(teste)}.",
         "Monitor = as condições do artigo (janelas, perda, φ7, φ9). **Limiares** = só MIN ≤ v < MAX, perda ≤ TARGET e rótulo 102 "
         "(sem φ9, sem tempo, sem grafo). **SPC** = média ± 3σ por circuito e fase com janela, ajustada nos ciclos sem falha do projeto.",
         "Paradas do operador e rotulagem cruzada ficam fora da matriz; DADO_INVALIDO também (ver `resultados/dados_invalidos/`).",
         "O SPC ingênuo (média ± 3σ, sem tratar zeros nem a forma da distribuição) alarma em muitos ciclos sem falha; a causa não foi investigada e ele serve só como referência de piso.", ""]
    for titulo, cs, nota in (
            ("A. Todos os ciclos (φ9 do monitor calibrada com todos os ciclos, como no artigo v17; SPC ajustada no projeto)", legado, "legado"),
            ("B. Só o conjunto de teste (φ9 do monitor e SPC calibradas só no projeto)", teste, "teste")):
        L += [f"## {titulo}", "", CAB]
        if nota == "legado":
            cs_ = cs
            # o legado nao tem 'conjunto' do corte; recoloca para o SPC e para as matrizes
            fixo = {c["id"]: c for c in out}
            cs_ = [dict(c, conjunto=fixo[c["id"]]["conjunto"]) for c in cs if c["id"] in fixo]
        else:
            cs_ = cs
        for nome, f in (("monitor (φ1–φ9)", alarme_monitor), ("baseline de limiares", a_lim), ("SPC média ± 3σ", a_spc)):
            L.append(linha_matriz(nome, matriz(cs_, f)))
        L.append("")
        if nota == "legado":
            L += ["Mesmas contas contando as paradas do operador como positivas:", "", CAB]
            for nome, f in (("monitor (φ1–φ9)", alarme_monitor), ("baseline de limiares", a_lim), ("SPC média ± 3σ", a_spc)):
                L.append(linha_matriz(nome, matriz(cs_, f, paradas_positivas=True)))
            L.append("")
    # diferenca monitor x limiares, no conjunto todo (legado)
    fixo = {c["id"]: c for c in out}
    dif_m_so = [c for c in legado if (not c["cross"]) and alarme_monitor(c) and not a_lim(c)]
    dif_l_so = [c for c in legado if (not c["cross"]) and a_lim(c) and not alarme_monitor(c)]
    so_phi9 = [c for c in dif_m_so if c["flags"] == {"phi5"}]
    L += ["## Onde o baseline de limiares diverge do monitor (todos os ciclos, exceto rotulagem cruzada)", "",
          f"- Monitor alarma e o baseline de limiares não: **{len(dif_m_so)}** ciclos; destes, {len(so_phi9)} são só φ9 "
          f"({sum(1 for c in so_phi9 if c['falha'])} com falha do controlador, {sum(1 for c in so_phi9 if not c['falha'])} sem falha), "
          f"e {len(dif_m_so) - len(so_phi9)} têm outra condição ({', '.join(sorted({f for c in dif_m_so for f in c['flags'] if f != 'phi5'})) or '—'}).",
          f"- Baseline de limiares alarma e o monitor não: **{len(dif_l_so)}** ciclos.", ""]
    tp_m, fn_m, fp_m, tn_m = matriz(legado, alarme_monitor)
    tp_l, fn_l, fp_l, tn_l = matriz(legado, a_lim)
    empata = (tp_m, fn_m) == (tp_l, fn_l)
    L += ["## Conclusão", "",
          f"- **Detecção:** {'o baseline de limiares empata com o monitor' if empata else 'o baseline de limiares NÃO empata com o monitor'} "
          f"(monitor TP/FN {tp_m}/{fn_m}; limiares {tp_l}/{fn_l}).",
          f"- **Falsos positivos:** monitor {fp_m}; limiares {fp_l}. A diferença ({fp_m - fp_l}) vem das condições que o baseline não tem "
          "(na prática φ9, a duração do ciclo calibrada em p99 × 1,10).",
          "- Isto não diminui a verificação formal: o baseline não tem prova de que a decisão está certa para todas as entradas do harness, "
          "nem a φ8 e a φ10 (que o dado do banco não permite avaliar). Mostra apenas que, **sobre o dado histórico**, as condições de valor "
          "e de perda já explicam toda a detecção.", ""]
    d = os.path.join(saida, "baselines")
    _w(d, "baselines.md", L)
    _csv(d, "baselines.csv", ["conjunto", "metodo", "TP", "FN", "FP", "TN"],
         [(cj, nome, *matriz(cs, f)) for cj, cs in (("todos_legado", [dict(c, conjunto=fixo[c['id']]['conjunto']) for c in legado if c['id'] in fixo]), ("teste", teste))
          for nome, f in (("monitor", alarme_monitor), ("limiares", a_lim), ("spc", a_spc))])
    _csv(d, "divergencias_monitor_vs_limiares.csv", ["ID_RESULTADO", "circuito", "data", "controlador_reprovou", "monitor_flags", "limiares_flags"],
         [(c["id"], NOME[c["proc"]], c["dt"], int(c["falha"]), "+".join(sorted(c["flags"])), "+".join(sorted(B.veredito_limiares(c["valores"], c["par_d"], c["idf"], niv[c["proc"]])[1])))
          for c in legado if (not c["cross"]) and alarme_monitor(c) != a_lim(c)])
    return L


def divisao(D, corte, out, cal, cal_leg, legado, saida, nome_dump):
    L = [f"# Divisão cronológica projeto/teste — receita {D['id_receita']} ({os.path.basename(nome_dump)})", "",
         f"Corte: **{corte}**. Tudo o que vem do dado (limite de φ9 = p99 × 1,10 dos ciclos sem falha; limite de 'TEMPOTESTE baixo' do item de abortados; "
         "modelo SPC) usa só os ciclos **anteriores** ao corte. As métricas do conjunto de teste valem só para ciclos a partir do corte.", "",
         "Limite de φ9 calibrado só no projeto: " + ", ".join(f"{NOME[p]} {pc(v[0],1)} s (n = {v[1][0]})" for p, v in sorted(cal.items())), ""]
    L += [CAB.replace("método", "conjunto / circuito")]
    linhas_csv = []
    for conj in ("projeto", "teste"):
        for proc in ("1", "2", None):
            cs = [c for c in out if c["conjunto"] == conj and (proc is None or c["proc"] == proc)]
            m = matriz(cs, alarme_monitor)
            L.append(linha_matriz(f"{conj} — {NOME[proc] if proc else 'ambos'}", m))
            linhas_csv.append((conj, NOME[proc] if proc else "ambos", *m))
    L.append("")
    teste = [c for c in out if c["conjunto"] == "teste"]
    fp_t = matriz(teste, alarme_monitor)[2]
    tn_t = matriz(teste, alarme_monitor)[3]
    # reproduz o numero do artigo v17 ("53 em 9.138"): ciclos sem falha da 2a metade com QUALQUER alarme, phi9 calibrada com TODOS os ciclos
    leg_t = [c for c in legado if c["dt"][:10] >= corte and not c["falha"]]
    n53 = sum(1 for c in leg_t if c["flags"])
    inv_t = [c for c in leg_t if c["invalido"]]
    iguais = all(abs(cal[p][0] - cal_leg[p][0]) < 1e-9 for p in cal)
    L += ["## FP total fora da amostra", "",
          f"- **Reprodução do artigo v17:** {n53} FP em {len(leg_t)} ciclos sem falha da segunda metade (todas as condições; φ9 calibrada com todos os ciclos) = {pc(100*n53/len(leg_t))}%.",
          f"- **Com a calibração só no projeto e DADO_INVALIDO fora da matriz:** {fp_t} FP em {fp_t + tn_t} = **{pc(100*fp_t/(fp_t+tn_t))}%**. "
          f"A diferença de denominador ({len(leg_t)} → {fp_t + tn_t}) são os {len(inv_t)} ciclos DADO_INVALIDO sem falha do teste "
          f"(IDs {', '.join(str(c['id']) for c in inv_t) or '—'}), nenhum deles alarmado.",
          ("- **Calibração de φ9:** o limite calibrado só no projeto coincide com o do conjunto todo "
           f"({', '.join(NOME[p] + ' ' + pc(cal[p][0], 1) + ' s' for p in sorted(cal))}), porque o TEMPOTESTE é inteiro em segundos e o p99 não mudou; "
           "por isso o número do artigo já era fora da amostra também para φ9, e os números coincidem.") if iguais else
          ("- **Calibração de φ9:** os limites diferem (projeto: " + ", ".join(NOME[p] + " " + pc(cal[p][0], 1) + " s" for p in sorted(cal)) +
           "; todos: " + ", ".join(NOME[p] + " " + pc(cal_leg[p][0], 1) + " s" for p in sorted(cal_leg)) + "), então o número do artigo não é totalmente fora da amostra."),
          ""]
    solo9 = {}
    for proc in ("1", "2"):
        ts = [c for c in teste if c["proc"] == proc and not c["falha"] and not c["invalido"]]
        solo9[proc] = (sum(1 for c in ts if "phi5" in c["flags"]), len(ts))
    L += ["- FP de φ9 sozinha no teste (limite do projeto): " + "; ".join(f"{NOME[p]} {k}/{n} = {pc(100*k/n)}%" for p, (k, n) in solo9.items()), ""]
    d = os.path.join(saida, "divisao_cronologica")
    _w(d, "divisao.md", L)
    _csv(d, "divisao.csv", ["conjunto", "circuito", "TP", "FN", "FP", "TN"], linhas_csv)
    return L


def auditoria(D, corte, out, cal, saida, nome_dump):
    todos = out
    cats = Counter()
    disc = []
    for c in todos:
        if c["cross"]:
            cats["ANOMALIA_ROTULAGEM"] += 1
        elif c["stop"]:
            cats["PARADA_OPERADOR"] += 1
        elif c["invalido"]:
            cats["DADO_INVALIDO"] += 1
    m = matriz(todos, alarme_monitor)
    tp, fn, fp, tn = m
    abort = [c for c in todos if c["abortado"] and alarme_monitor(c) and not c["cross"] and not c["stop"] and not c["invalido"]]
    # sensibilidade ao limiar de TEMPOTESTE baixo
    L = [f"# Auditoria das discordâncias — receita {D['id_receita']} ({os.path.basename(nome_dump)})", "",
         "Concordâncias = TP + TN; discordâncias = FN + FP. Calibração de φ9 com todos os ciclos (como no artigo v17); "
         f"o limite de ‘TEMPOTESTE baixo’ do circuito é o p1 dos ciclos sem falha: {', '.join(NOME[p] + ' ' + pc(v, 0) + ' s' for p, v in sorted(A.limiar_tempo_baixo(D).items()))}.", "",
         f"- Concordâncias: **{tp + tn}** (TP {tp} + TN {tn}); discordâncias: **{fn + fp}** (FN {fn} + FP {fp}).",
         f"- **ABORTADO_REGISTRADO_APROVADO:** {len(abort)} ciclos (subconjunto dos FP; PV de janela = 0,00 com MIN > 0 e TEMPOTESTE ≤ p1). "
         f"FP estrito (sem esses) = {fp - len(abort)}; FP total (somados) = {fp}.",
         f"- Fora da matriz: {dict(cats)}.", ""]
    L += ["Métricas com e sem as paradas do operador:", "", CAB]
    L.append(linha_matriz("paradas do operador à parte (C)", matriz(todos, alarme_monitor)))
    L.append(linha_matriz("paradas do operador como positivas (B)", matriz(todos, alarme_monitor, paradas_positivas=True)))
    L.append("")
    L += ["Sensibilidade da definição de ABORTADO ao limiar de TEMPOTESTE (percentil dos sem falha do circuito):", "",
          "| percentil | ciclos ABORTADO (e alarmados) |", "|---|---|"]
    for pct in (0.0, 0.001, 0.01, 0.05, 0.10, 1.0):
        out2, _ = A.avaliar_tudo(D, pct_tempo_baixo=pct)
        n2 = sum(1 for c in out2 if c["abortado"] and alarme_monitor(c) and not c["cross"] and not c["stop"] and not c["invalido"])
        L.append(f"| p{pct*100:g} | {n2} |")
    L.append("")
    ab_ids = {c["id"] for c in abort}
    linhas = []
    for c in todos:
        if c["cross"] or c["stop"] or c["invalido"]:
            continue
        al = alarme_monitor(c)
        if al == c["falha"]:
            continue
        tipo = "FN" if c["falha"] else ("ABORTADO_REGISTRADO_APROVADO" if c["id"] in ab_ids else "FP")
        descr = D["falhas"].get(c["idf"], {}).get("descricao", "")
        if al:
            for prop in sorted(c["flags"]):
                det = c["res"][prop][1]
                linhas.append((c["id"], NOME[c["proc"]], c["dt"], c["par"], tipo, prop, det.split(" -- ")[0] if " -- " in det else det, det, f"{c['idf']} {descr}", c["tt"]))
        else:
            linhas.append((c["id"], NOME[c["proc"]], c["dt"], c["par"], tipo, "(nenhuma)", "", "", f"{c['idf']} {descr}", c["tt"]))
    d = os.path.join(saida, "auditoria")
    _csv(d, "discordancias.csv", ["ID_RESULTADO", "circuito", "data", "revisao_ID_PARAMETRO", "tipo", "condicao_disparada", "valor_medido",
                                   "valor_e_limite", "rotulo_do_controlador", "TEMPOTESTE_s"], linhas)
    L += [f"`discordancias.csv`: {len(linhas)} linhas (uma por condição disparada; FN com condição '(nenhuma)'); coluna `valor_e_limite` traz o valor e o limite "
          "como o monitor os viu. Para auditar: amostrar os `ABORTADO_REGISTRADO_APROVADO` e os FP de φ9 e conferir com o engenheiro se o ciclo rodou de fato.", ""]
    _w(d, "auditoria.md", L)
    return L


def invalidos(D, out, saida, nome_dump):
    inv = [c for c in out if c["invalido"]]
    por_proc = {}
    for r in D["linhas"]:
        por_proc.setdefault(r[2], []).append(r)
    for v in por_proc.values():
        v.sort(key=lambda r: int(r[0]))
    pos = {(r[2], r[0]): i for p, v in por_proc.items() for i, r in enumerate(v)}
    L = [f"# DADO_INVALIDO — receita {D['id_receita']} ({os.path.basename(nome_dump)})", "",
         "Critério (só na camada de validação em lote; o núcleo não muda): TEMPOTESTE < 0, ou TEMPOTESTE fora de [−1200; 4000], ou algum PV fora de [−50; 3000].",
         f"Ciclos marcados: **{len(inv)}** (ficam fora de TP/FN/FP/TN nos relatórios novos; o relatório legado ainda os conta como TN).", "",
         "| ID_RESULTADO | circuito | data | TEMPOTESTE | motivo | rótulo | alarme do monitor |", "|---|---|---|---|---|---|---|"]
    for c in sorted(inv, key=lambda c: c["dt"]):
        pv = V.parse_valores_pv(c["valores"])
        motivo = []
        if c["tt"] < 0:
            motivo.append("TEMPOTESTE < 0")
        if not (A.FAIXA_TEMPOTESTE[0] <= c["tt"] <= A.FAIXA_TEMPOTESTE[1]):
            motivo.append("TEMPOTESTE fora da faixa")
        if any(not (A.FAIXA_PV[0] <= v <= A.FAIXA_PV[1]) for v in pv.values()):
            motivo.append("PV fora da faixa")
        L.append(f"| {c['id']} | {NOME[c['proc']]} | {c['dt']} | {pc(c['tt'],0)} | {', '.join(motivo)} | {D['falhas'].get(c['idf'],{}).get('descricao','?')} | {'sim' if c['flags'] else 'não'} |")
    _csv(os.path.join(saida, "dados_invalidos"), "dados_invalidos.csv", ["ID_RESULTADO", "circuito", "data", "TEMPOTESTE_s", "rotulo", "alarme"],
         [(c["id"], NOME[c["proc"]], c["dt"], c["tt"], D["falhas"].get(c["idf"], {}).get("descricao", "?"), int(bool(c["flags"]))) for c in inv])
    L += ["", "## O que o banco mostra em torno de cada ciclo (investigação; sem inferir causa)", ""]
    cols = ["ID_RESULTADO", "ID_PRODUTO", "ID_PROCESSO", "ID_RECEITA", "ID_PARAMETRO", "ID_OPERADOR", "ID_FALHA", "VALORES", "STATUS",
            "MODO_OPERACAO", "TEMPOTESTE", "DATAHORATESTE", "CFV"]
    for c in sorted(inv, key=lambda c: c["dt"]):
        v = por_proc[c["proc"]]
        i = pos[(c["proc"], str(c["id"]))]
        L.append(f"### ID {c['id']} — {NOME[c['proc']]} — {c['dt']} — TEMPOTESTE {pc(c['tt'],0)} s")
        L.append("| posição | ID_RESULTADO | data | TEMPOTESTE | ID_PRODUTO | ID_OPERADOR | STATUS | MODO | ID_FALHA |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for k in range(max(0, i - 2), min(len(v), i + 3)):
            r = dict(zip(cols, v[k]))
            L.append(f"| {'**este**' if k == i else k - i} | {r['ID_RESULTADO']} | {r['DATAHORATESTE']} | {r['TEMPOTESTE']} | {r['ID_PRODUTO']} | {r['ID_OPERADOR']} | {r['STATUS']} | {r['MODO_OPERACAO']} | {r['ID_FALHA']} |")
        r = dict(zip(cols, v[i]))
        L += ["", f"VALORES: `{r['VALORES'][:200]}`", f"CFV: `{r['CFV'][:80]}`", ""]
    _w(os.path.join(saida, "dados_invalidos"), "dados_invalidos.md", L)
    return L


def gerar(args, dump_path):
    D = A.carregar(dump_path, args.id_receita)
    saida = args.saida
    corte, legado, cal_leg, out, cal = preparar(D, args)
    print(f"\n[lote] corte cronologico = {corte}; saida em {saida}/")
    if args.com_baselines:
        baselines(D, corte, legado, out, cal, saida, dump_path)
        print("[lote] baselines -> baselines/baselines.md")
    if args.data_corte or args.fracao_projeto is not None:
        divisao(D, corte, out, cal, cal_leg, legado, saida, dump_path)
        print("[lote] divisao cronologica -> divisao_cronologica/divisao.md")
    if args.auditoria:
        auditoria(D, corte, legado, cal_leg, saida, dump_path)
        print("[lote] auditoria -> auditoria/auditoria.md e discordancias.csv")
    if args.invalidos:
        invalidos(D, legado, saida, dump_path)
        print("[lote] dados invalidos -> dados_invalidos/")
