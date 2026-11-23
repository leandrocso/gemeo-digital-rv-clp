# -*- coding: utf-8 -*-
"""
baseline_estat.py -- item 4 (v19): SPC robusto, diagnostico do SPC ingenuo, teste pareado (McNemar exato) e bootstrap por bloco.

Reaproveita analise_dumps (avaliador do artigo), baseline_limiares (limiares fixos e SPC ingenuo) e relatorios_lote (matriz, IC de Wilson).
NAO usa nem altera o nucleo. Tudo que vem do dado (SPC, calibracao de phi9) e ajustado SO no conjunto de projeto (ciclos anteriores ao corte
cronologico); as metricas "teste" valem so para ciclos a partir do corte; "total" usa a phi9 calibrada com todos os ciclos (como no artigo).

Variantes de SPC (todas por circuito e fase com janela, ajustadas nos ciclos SEM FALHA e validos do projeto; alarme = qualquer fase fora da banda):
  S0  ingenuo (v18): media +- 3 sigma, pooled por (circuito, fase).
  S1  robusto: mediana +- 3 * 1,4826 * MAD, pooled por (circuito, fase).
  S2  percentis 0,5 / 99,5, pooled por (circuito, fase) -- tem FP nominal de ~1% POR FASE por construcao.
  S3  robusto por (circuito, fase, REVISAO da receita), com >= 20 ciclos de projeto na revisao; senao cai na S1.
  S4  robusto sobre o valor NORMALIZADO pela janela da revisao, u = (v - MIN) / (MAX - MIN), pooled por (circuito, fase).

Uso:  python baseline_estat.py --sql dump_sintetico.sql [--saida resultados] [--fracao-projeto 0.5] [--bootstrap 5000]
Saidas (resultados/baselines/): spc_robusto_e_diagnostico.md, spc_robusto.csv, pareado_mcnemar.csv, bootstrap_bloco.csv, pareado_e_bootstrap.md
"""
from __future__ import annotations

import argparse
import collections
import csv
import math
import os
import statistics

import numpy as np
from scipy.stats import binomtest

import analise_dumps as A
import baseline_limiares as B
import receita_sql
import relatorios_lote as R
import validar_dados_reais as V

MIN_REVISAO = 20      # ciclos de projeto minimos para uma banda por revisao (S3)
PISO_MAD = 0.005      # resolucao do PV gravado (2 casas): evita banda de largura zero quando MAD = 0
K_SIGMA = 3.0
SEMENTE = 20261105


# ------------------------------------------------------------------ SPC robusto
def _med_mad(xs):
    med = statistics.median(xs)
    mad = 1.4826 * statistics.median([abs(x - med) for x in xs])
    return med, max(mad, PISO_MAD)


def _bons(projeto):
    """ciclos de projeto sem falha do CLP, nao cruzados, nao parada, nao invalidos"""
    return [c for c in projeto if not c["falha"] and not c["cross"] and not c["stop"] and not c["invalido"]]


def _u(c, fase):
    par = c["par_d"][fase]
    return (V.parse_valores_pv(c["valores"])[fase] - par["min"]) / (par["max"] - par["min"])


def ajusta_variantes(projeto):
    bons = _bons(projeto)
    pooled, por_rev, norm, pct = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for c in bons:
        pv = V.parse_valores_pv(c["valores"])
        for fase in receita_sql.fases_com_janela(c["par_d"]):
            if fase in pv:
                pooled[(c["proc"], fase)].append(pv[fase])
                por_rev[(c["proc"], fase, c["par"])].append(pv[fase])
                norm[(c["proc"], fase)].append(_u(c, fase))
    m = {"S0": B.ajustar_spc(projeto)}
    m["S1"] = {k: _med_mad(v) for k, v in pooled.items() if len(v) >= 5}
    m["S2"] = {k: (float(np.percentile(v, 0.5)), float(np.percentile(v, 99.5))) for k, v in pooled.items() if len(v) >= 5}
    m["S3"] = {k: _med_mad(v) for k, v in por_rev.items() if len(v) >= MIN_REVISAO}
    m["S4"] = {k: _med_mad(v) for k, v in norm.items() if len(v) >= 5}
    return m


def fases_alarmadas(c, variante, modelos):
    """conjunto de fases fora da banda da variante (vazio = sem alarme)"""
    pv = V.parse_valores_pv(c["valores"])
    out = set()
    for fase in receita_sql.fases_com_janela(c["par_d"]):
        if fase not in pv:
            continue
        v, proc = pv[fase], c["proc"]
        if variante == "S0":
            mu_sd = modelos["S0"].get((proc, fase))
            if mu_sd is None:
                continue
            mu, sd, _n = mu_sd
            if (sd == 0.0 and v != mu) or (sd > 0.0 and abs(v - mu) > K_SIGMA * sd):
                out.add(fase)
        elif variante in ("S1", "S4"):
            mm = modelos[variante].get((proc, fase))
            if mm is None:
                continue
            x = v if variante == "S1" else _u(c, fase)
            if abs(x - mm[0]) > K_SIGMA * mm[1]:
                out.add(fase)
        elif variante == "S2":
            lh = modelos["S2"].get((proc, fase))
            if lh is not None and (v < lh[0] or v > lh[1]):
                out.add(fase)
        elif variante == "S3":
            mm = modelos["S3"].get((proc, fase, c["par"])) or modelos["S1"].get((proc, fase))
            if mm is not None and abs(v - mm[0]) > K_SIGMA * mm[1]:
                out.add(fase)
    return out


NOMES = {"S0": "SPC ingênuo (média ± 3σ)", "S1": "SPC robusto (mediana ± 3 MAD)", "S2": "percentis 0,5 / 99,5",
         "S3": "SPC robusto por revisão (n ≥ 20; senão S1)", "S4": "SPC robusto sobre valor normalizado pela janela"}


# ------------------------------------------------------------------ pareado e bootstrap
def valido_na_matriz(c):
    return not (c["cross"] or c["stop"] or c["invalido"])


def pareado(cs, fa, fb):
    """McNemar exato (binomial bilateral sobre as discordancias) para ciclos SEM falha (alarme falso) e COM falha (detecao)."""
    res = {}
    for rotulo, falha in (("sem_falha", False), ("com_falha", True)):
        a_so = b_so = ambos = nenhum = 0
        for c in cs:
            if not valido_na_matriz(c) or c["falha"] != falha:
                continue
            a, b = fa(c), fb(c)
            a_so += a and not b
            b_so += b and not a
            ambos += a and b
            nenhum += (not a) and (not b)
        n = a_so + b_so
        p = 1.0 if n == 0 else float(binomtest(min(a_so, b_so), n, 0.5).pvalue)
        res[rotulo] = dict(a_so=a_so, b_so=b_so, ambos=ambos, nenhum=nenhum, p=p)
    return res


def bootstrap_bloco(cs, metodos, chave, reps, semente=SEMENTE):
    """Reamostra BLOCOS (revisao ou mes) com reposicao; devolve, por metodo, IC95 percentil de deteccao e de FP, e da diferenca de FP
    entre o 1o metodo e cada um dos outros. `metodos`: {nome: alarme(c)}."""
    nomes = list(metodos)
    blocos = {}
    for c in cs:
        if not valido_na_matriz(c):
            continue
        b = blocos.setdefault(chave(c), np.zeros(2 + 2 * len(nomes)))
        if c["falha"]:
            b[0] += 1
        else:
            b[1] += 1
        for k, nm in enumerate(nomes):
            if metodos[nm](c):
                b[2 + 2 * k + (0 if c["falha"] else 1)] += 1   # TP ou FP
    M = np.array(list(blocos.values()))
    rng = np.random.default_rng(semente)
    nb = len(M)
    soma = np.zeros((reps, M.shape[1]))
    for r in range(reps):
        cont = np.bincount(rng.integers(0, nb, nb), minlength=nb)
        soma[r] = cont @ M
    tot = M.sum(axis=0)
    out = {}
    for k, nm in enumerate(nomes):
        with np.errstate(divide="ignore", invalid="ignore"):
            det = soma[:, 2 + 2 * k] / soma[:, 0]
            fpr = soma[:, 3 + 2 * k] / soma[:, 1]
        ic = lambda v: tuple(float(x) for x in np.nanpercentile(v, [2.5, 97.5]))
        out[nm] = dict(blocos=nb, det=(tot[2 + 2 * k], tot[0], ic(det)), fpr=(tot[3 + 2 * k], tot[1], ic(fpr)))
        if k > 0:
            with np.errstate(divide="ignore", invalid="ignore"):
                d = soma[:, 3] / soma[:, 1] - soma[:, 3 + 2 * k] / soma[:, 1]
            out[nm]["dfpr_vs_primeiro"] = (float(tot[3] / tot[1] - tot[3 + 2 * k] / tot[1]), ic(d))
    return out


# ------------------------------------------------------------------ relatorios
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--saida", default="resultados")
    ap.add_argument("--fracao-projeto", type=float, default=0.5)
    ap.add_argument("--bootstrap", type=int, default=5000)
    args = ap.parse_args(argv)
    D = A.carregar(args.sql, args.id_receita)
    corte = A.data_de_corte(D, args.fracao_projeto)
    legado, _ = A.avaliar_tudo(D)
    out, _ = A.avaliar_tudo(D, corte=corte)
    fixo = {c["id"]: c for c in out}
    total = [dict(c, conjunto=fixo[c["id"]]["conjunto"]) for c in legado if c["id"] in fixo]
    projeto = [c for c in out if c["conjunto"] == "projeto"]
    teste = [c for c in out if c["conjunto"] == "teste"]
    modelos = ajusta_variantes(projeto)
    niv = D["cod_niv"]
    a_mon = R.alarme_monitor
    a_lim = lambda c: B.veredito_limiares(c["valores"], c["par_d"], c["idf"], niv[c["proc"]])[0]
    a_s = {k: (lambda c, k=k: bool(fases_alarmadas(c, k, modelos))) for k in ("S0", "S1", "S2", "S3", "S4")}
    metodos = {"monitor (φ1–φ9)": a_mon, "limiares fixos": a_lim, **{NOMES[k]: a_s[k] for k in a_s}}
    pasta = os.path.join(args.saida, "baselines")
    os.makedirs(pasta, exist_ok=True)

    # ---------------- 1) SPC robusto: matrizes e Wilson
    L = [f"# SPC robusto e diagnóstico do SPC ingênuo — receita {D['id_receita']} ({os.path.basename(args.sql)})", "",
         f"Corte cronológico **{corte}**; projeto {len(projeto)} ciclos, teste {len(teste)}. Bandas ajustadas só nos ciclos sem falha, válidos, do projeto. "
         "Paradas do operador, rotulagem cruzada e dado inválido ficam fora da matriz. φ9 do monitor: calibrada só no projeto (teste) ou com todos os ciclos (total, como no artigo).", "",
         "Variantes: " + "; ".join(f"**{k}** = {v}" for k, v in NOMES.items()) + ". "
         "S2 tem falso positivo nominal de ≈ 1% **por fase** por construção (0,5% em cada cauda); com 3 a 4 fases com janela, ≈ 3 a 4% por ciclo, mesmo em dado perfeitamente estável.", ""]
    linhas_csv = []
    for titulo, cs in (("A. Conjunto de teste (ciclos a partir do corte)", teste), ("B. Todos os ciclos", total)):
        L += [f"## {titulo}", "", R.CAB]
        for nm, f in metodos.items():
            m = R.matriz(cs, f)
            L.append(R.linha_matriz(nm, m))
            det, fpr, prec = R.metricas(m)
            linhas_csv.append([titulo[:1], nm, *m, f"{det[0]}/{det[1]}", f"{fpr[0]}/{fpr[1]}"])
        L.append("")
    with open(os.path.join(pasta, "spc_robusto.csv"), "w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh, delimiter=";")
        wr.writerow(["conjunto", "metodo", "TP", "FN", "FP", "TN", "deteccao", "fp"])
        wr.writerows(linhas_csv)

    # ---------------- 2) diagnostico do SPC ingenuo (conjunto de teste)
    L += ["## Por que o SPC ingênuo alarma em 21% dos ciclos sem falha?", "",
          "Diagnóstico sobre os falsos positivos do SPC ingênuo (S0) no conjunto de teste, ciclos sem falha (hipóteses testadas com os dados; nada além disso é afirmado).", ""]
    sem_falha = [c for c in teste if valido_na_matriz(c) and not c["falha"]]
    fp0 = [c for c in sem_falha if a_s["S0"](c)]
    n_sf = len(sem_falha)
    revs_proj = {c["par"] for c in projeto}
    cont_fase = collections.Counter(f for c in fp0 for f in fases_alarmadas(c, "S0", modelos))
    dentro_janela = 0
    com_zero = 0
    rev_nova = 0
    monitor_tambem = 0
    for c in fp0:
        pv = V.parse_valores_pv(c["valores"])
        fs = fases_alarmadas(c, "S0", modelos)
        par = c["par_d"]
        if all(par[f]["min"] <= pv[f] < par[f]["max"] for f in fs):
            dentro_janela += 1
        if any(abs(pv[f]) < 0.005 for f in fs):
            com_zero += 1
        rev_nova += c["par"] not in revs_proj
        monitor_tambem += bool(c["flags"])
    L += [f"- FP do S0: **{len(fp0)}** de {n_sf} ciclos sem falha do teste ({R.pc(100*len(fp0)/n_sf)}%).",
          f"- Por fase (um ciclo pode ter mais de uma): {dict(sorted(cont_fase.items()))}.",
          f"- **Dentro da janela da receita:** em {dentro_janela} desses ciclos ({R.pc(100*dentro_janela/max(1,len(fp0)))}%), todas as fases fora da banda do SPC estão dentro de [MIN, MAX) da própria revisão: o SPC alarma onde a receita aceita.",
          f"- Valor 0,00 numa fase alarmada: {com_zero} ciclos ({R.pc(100*com_zero/max(1,len(fp0)))}%).",
          f"- Revisão da receita que não existe no projeto: {rev_nova} ciclos ({R.pc(100*rev_nova/max(1,len(fp0)))}%).",
          f"- O monitor também alarma em {monitor_tambem} desses ciclos.", ""]
    # mistura de revisoes: sigma pooled x sigma intra-revisao
    por_rev, pooled = collections.defaultdict(list), collections.defaultdict(list)
    for c in _bons(projeto):
        pv = V.parse_valores_pv(c["valores"])
        for fase in receita_sql.fases_com_janela(c["par_d"]):
            if fase in pv:
                pooled[(c["proc"], fase)].append(pv[fase])
                por_rev[(c["proc"], fase, c["par"])].append(pv[fase])
    L += ["Mistura de revisões (projeto, sem falha): σ agregado por (circuito, fase) contra a mediana dos σ dentro de cada revisão (n ≥ 20).", "",
          "| circuito | fase | n | σ agregado | σ mediano intra-revisão | nº de revisões | razão |", "|---|---|---|---|---|---|---|"]
    for (proc, fase), xs in sorted(pooled.items()):
        sds = [statistics.pstdev(v) for (p, f, _r), v in por_rev.items() if p == proc and f == fase and len(v) >= MIN_REVISAO]
        if sds:
            sd_all, sd_in = statistics.pstdev(xs), statistics.median(sds)
            L.append(f"| {R.NOME[proc]} | {fase} | {len(xs)} | {R.pc(sd_all)} | {R.pc(sd_in)} | {len(sds)} | {R.pc(sd_all / sd_in if sd_in else float('nan'), 1)} |")
    # contrafactuais
    def fp_de(f):
        return sum(1 for c in sem_falha if f(c))
    sem_zero = _bons([c for c in projeto if not any(abs(x) < 0.005 for x in V.parse_valores_pv(c["valores"]).values())])
    mod_sz = dict(modelos)
    mod_sz["S0"] = B.ajustar_spc([c for c in projeto if c in sem_zero or c["falha"]])
    L += ["", "Contrafactuais (FP sobre os ciclos sem falha do teste):", "",
          "| variante | FP | % |", "|---|---|---|"]
    for nm, f in (("S0 ingênuo (v18)", a_s["S0"]), ("S0 ajustado sem os ciclos de projeto com PV = 0,00", lambda c: bool(fases_alarmadas(c, "S0", mod_sz))),
                  ("S1 mediana ± 3 MAD (cauda mais robusta)", a_s["S1"]), ("S3 por revisão (n ≥ 20)", a_s["S3"]), ("S4 normalizado pela janela", a_s["S4"]),
                  ("limiares fixos", a_lim), ("monitor", a_mon)):
        k = fp_de(f)
        L.append(f"| {nm} | {k} | {R.pc(100*k/n_sf)}% |")
    L += ["", "Leitura (só o que a tabela sustenta): se S1/S3/S4 baixam o FP em relação a S0, a parte do excesso explicada por caudas pesadas, por mistura de revisões ou por valores 0,00 é a diferença entre as linhas; "
          "o que sobra mesmo no S4 não foi explicado. O SPC não usa os limites da receita (exceto no S4, só para normalizar), então alarmar dentro da janela não é, por si, um defeito do SPC."]
    with open(os.path.join(pasta, "spc_robusto_e_diagnostico.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    # ---------------- 3) pareado (McNemar exato) e Wilson
    P = [f"# Teste pareado (McNemar exato) e bootstrap por bloco — receita {D['id_receita']}", "",
         "McNemar exato = teste binomial bilateral (p = 0,5) sobre as discordâncias entre dois métodos no mesmo conjunto de ciclos. **Sem falha**: discordância = um método alarma e o outro não (alarme falso). "
         "**Com falha**: um detecta e o outro não. Ciclos de parada, rotulagem cruzada e dado inválido ficam de fora. Os ciclos de um mesmo bloco (revisão, mês) não são independentes: "
         "o p do McNemar supõe independência e deve ser lido junto com o bootstrap por bloco.", ""]
    pares = [("monitor (φ1–φ9)", "limiares fixos"), ("monitor (φ1–φ9)", NOMES["S1"]), ("monitor (φ1–φ9)", NOMES["S3"]), ("monitor (φ1–φ9)", NOMES["S4"]), ("monitor (φ1–φ9)", NOMES["S0"])]
    linhas_mc = []
    for titulo, cs in (("teste", teste), ("total", total)):
        P += [f"## McNemar — {titulo}", "", "| A | B | conjunto de ciclos | só A | só B | ambos | nenhum | p exato |", "|---|---|---|---|---|---|---|---|"]
        for na, nb_ in pares:
            r = pareado(cs, metodos[na], metodos[nb_])
            for rot in ("sem_falha", "com_falha"):
                x = r[rot]
                P.append(f"| {na} | {nb_} | {rot.replace('_', ' ')} | {x['a_so']} | {x['b_so']} | {x['ambos']} | {x['nenhum']} | {('< 1e-300' if x['p'] < 1e-300 else format(x['p'], '.3g'))} |")
                linhas_mc.append([titulo, na, nb_, rot, x["a_so"], x["b_so"], x["ambos"], x["nenhum"], f"{x['p']:.6g}"])
        P.append("")
    with open(os.path.join(pasta, "pareado_mcnemar.csv"), "w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh, delimiter=";")
        wr.writerow(["conjunto", "A", "B", "ciclos", "so_A", "so_B", "ambos", "nenhum", "p_exato"])
        wr.writerows(linhas_mc)

    # ---------------- 4) bootstrap por bloco
    P += [f"## Bootstrap por bloco ({args.bootstrap} reamostragens, semente {SEMENTE}; IC95 percentil)", "",
          "Blocos = revisão da receita (`ID_PARAMETRO`) ou mês do teste; reamostram-se blocos inteiros com reposição, o que respeita a dependência entre ciclos próximos. "
          "O IC de Wilson trata os ciclos como independentes e é mais estreito.", ""]
    linhas_bs = []
    chaves = {"revisão": lambda c: c["par"], "mês": lambda c: c["dt"][:7]}
    uso = {"monitor (φ1–φ9)": metodos["monitor (φ1–φ9)"], "limiares fixos": a_lim, NOMES["S1"]: a_s["S1"], NOMES["S4"]: a_s["S4"], NOMES["S0"]: a_s["S0"]}
    for titulo, cs in (("teste", teste), ("total", total)):
        for kb, chave in chaves.items():
            res = bootstrap_bloco(cs, uso, chave, args.bootstrap)
            P += [f"### {titulo} — blocos por {kb} ({next(iter(res.values()))['blocos']} blocos)", "",
                  "| método | detecção | IC95 Wilson | IC95 bootstrap | falso positivo | IC95 Wilson | IC95 bootstrap |", "|---|---|---|---|---|---|---|"]
            for nm, v in res.items():
                kd, nd, icd = v["det"]
                kf, nf, icf = v["fpr"]
                wd, wf = A.wilson(int(kd), int(nd)), A.wilson(int(kf), int(nf))
                P.append(f"| {nm} | {R.pc(100*kd/nd)}% ({int(kd)}/{int(nd)}) | [{R.pc(100*wd[0])}; {R.pc(100*wd[1])}] | [{R.pc(100*icd[0])}; {R.pc(100*icd[1])}] "
                         f"| {R.pc(100*kf/nf)}% ({int(kf)}/{int(nf)}) | [{R.pc(100*wf[0])}; {R.pc(100*wf[1])}] | [{R.pc(100*icf[0])}; {R.pc(100*icf[1])}] |")
                linhas_bs.append([titulo, kb, nm, int(kd), int(nd), f"{icd[0]:.5f}", f"{icd[1]:.5f}", int(kf), int(nf), f"{icf[0]:.5f}", f"{icf[1]:.5f}"])
            P += ["", "Diferença de FP (monitor − método), com IC95 bootstrap por bloco:", ""]
            for nm, v in res.items():
                if "dfpr_vs_primeiro" in v:
                    d, ic = v["dfpr_vs_primeiro"]
                    P.append(f"- vs {nm}: {R.pc(100*d)} pontos percentuais [{R.pc(100*ic[0])}; {R.pc(100*ic[1])}]")
            P.append("")
    with open(os.path.join(pasta, "bootstrap_bloco.csv"), "w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh, delimiter=";")
        wr.writerow(["conjunto", "bloco", "metodo", "TP", "positivos", "det_lo", "det_hi", "FP", "negativos", "fp_lo", "fp_hi"])
        wr.writerows(linhas_bs)
    with open(os.path.join(pasta, "pareado_e_bootstrap.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P) + "\n")
    print("\n".join(L[:14]))
    print("... salvo em", pasta)
    return dict(corte=corte, teste={nm: R.matriz(teste, f) for nm, f in metodos.items()}, total={nm: R.matriz(total, f) for nm, f in metodos.items()},
                mcnemar=linhas_mc, bootstrap=linhas_bs, fp_spc_ingenuo_teste=(len(fp0), n_sf))


if __name__ == "__main__":
    main()
