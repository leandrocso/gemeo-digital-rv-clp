# -*- coding: utf-8 -*-
"""
concordancia_auditoria.py -- item 6 (v19): concordancia entre dois avaliadores independentes da planilha resultados/auditoria/amostra_auditoria.csv.

Le as colunas classe_A e classe_B (preenchidas pelos avaliadores; este script NAO as preenche) e calcula: kappa de Cohen (nao ponderado) com IC95 por
bootstrap sobre os ciclos, concordancia observada, matriz de confusao e a proporcao de cada classe por avaliador. Se o gabarito
(amostra_auditoria_gabarito.csv) estiver na mesma pasta, tambem mostra a distribuicao das classes por categoria automatica.

Classes validas: falso_alarme | aborto_real | dado_invalido | ambiguo. Linhas com uma das colunas vazia sao ignoradas e contadas; classe invalida e erro.

Uso:  python concordancia_auditoria.py [--planilha resultados/auditoria/amostra_auditoria.csv] [--saida resultados/auditoria/concordancia_auditoria.md]
      python concordancia_auditoria.py --autoteste     (verifica as contas com classes sinteticas; NAO usa a planilha)
"""
from __future__ import annotations

import argparse
import collections
import csv
import os
import random
import sys

CLASSES = ("falso_alarme", "aborto_real", "dado_invalido", "ambiguo")


def kappa(pares, classes=CLASSES):
    n = len(pares)
    if n == 0:
        return float("nan"), float("nan")
    po = sum(a == b for a, b in pares) / n
    ca, cb = collections.Counter(a for a, _ in pares), collections.Counter(b for _, b in pares)
    pe = sum((ca[k] / n) * (cb[k] / n) for k in classes)
    return po, (float("nan") if pe == 1 else (po - pe) / (1 - pe))


def ic_bootstrap(pares, reps=5000, semente=20261105):
    rng = random.Random(semente)
    ks = []
    for _ in range(reps):
        amostra = [pares[rng.randrange(len(pares))] for _ in pares]
        k = kappa(amostra)[1]
        if k == k:
            ks.append(k)
    if not ks:
        return float("nan"), float("nan")
    ks.sort()
    return ks[int(0.025 * len(ks))], ks[min(len(ks) - 1, int(0.975 * len(ks)))]


def le(planilha):
    with open(planilha, encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    pares, vazias, ids = [], 0, []
    for r in linhas:
        a, b = (r.get("classe_A") or "").strip(), (r.get("classe_B") or "").strip()
        if not a or not b:
            vazias += 1
            continue
        for x in (a, b):
            if x not in CLASSES:
                sys.exit(f"classe invalida '{x}' no ciclo {r.get('id_amostra')}: use {', '.join(CLASSES)}")
        pares.append((a, b))
        ids.append(r["id_amostra"])
    return pares, ids, vazias, len(linhas)


def relatorio(pares, ids, vazias, total, gabarito=None):
    L = ["# Concordância entre avaliadores (auditoria humana)", ""]
    if not pares:
        return L + [f"Nenhum ciclo com classe_A e classe_B preenchidas ({total} linhas na planilha). Nada a calcular: as classes devem ser preenchidas pelos avaliadores."]
    po, k = kappa(pares)
    lo, hi = ic_bootstrap(pares)
    L += [f"- Ciclos com as duas classes: **{len(pares)}** de {total} (ignorados por coluna vazia: {vazias}).",
          f"- Concordância observada: **{100*po:.1f}%**; kappa de Cohen: **{k:.3f}** (IC95 bootstrap sobre ciclos: [{lo:.3f}; {hi:.3f}]).", "",
          "Matriz de confusão (linhas = avaliador A; colunas = avaliador B):", "", "| A \\ B | " + " | ".join(CLASSES) + " |", "|---|" + "---|" * len(CLASSES)]
    cont = collections.Counter(pares)
    for a in CLASSES:
        L.append(f"| {a} | " + " | ".join(str(cont[(a, b)]) for b in CLASSES) + " |")
    L += ["", "Proporção de cada classe por avaliador:", "", "| classe | A | B |", "|---|---|---|"]
    ca, cb = collections.Counter(a for a, _ in pares), collections.Counter(b for _, b in pares)
    for c in CLASSES:
        L.append(f"| {c} | {ca[c]} ({100*ca[c]/len(pares):.1f}%) | {cb[c]} ({100*cb[c]/len(pares):.1f}%) |")
    if gabarito:
        cat = {r["id_amostra"]: r["categoria_automatica"] for r in gabarito}
        L += ["", "Classe por categoria automática (avaliador A; só para análise, depois do julgamento):", "", "| categoria | " + " | ".join(CLASSES) + " |", "|---|" + "---|" * len(CLASSES)]
        por = collections.defaultdict(collections.Counter)
        for (a, _b), i in zip(pares, ids):
            por[cat.get(i, "?")][a] += 1
        for kcat, c in sorted(por.items()):
            L.append(f"| {kcat} | " + " | ".join(str(c[x]) for x in CLASSES) + " |")
    L += ["", "Kappa com poucos ciclos ou com uma classe dominante é instável (o paradoxo do kappa): leia o IC e a matriz, não só o número."]
    return L


def autoteste():
    """contas conferidas a mao: 10 ciclos, A e B discordam em 2 -> po = 0,8"""
    pares = [("falso_alarme", "falso_alarme")] * 5 + [("aborto_real", "aborto_real")] * 3 + [("falso_alarme", "ambiguo"), ("ambiguo", "aborto_real")]
    po, k = kappa(pares)
    # pe = (0,6*0,5) + (0,3*0,4) + (0,1*0,1) -> classes: falso_alarme A=0,6 B=0,5; aborto_real A=0,3 B=0,4; ambiguo A=0,1 B=0,1; dado_invalido 0
    pe = 0.6 * 0.5 + 0.3 * 0.4 + 0.1 * 0.1
    assert abs(po - 0.8) < 1e-12 and abs(k - (0.8 - pe) / (1 - pe)) < 1e-12, (po, k, pe)
    k_deg = kappa([("ambiguo", "ambiguo")] * 4)[1]          # uma unica classe: pe = 1 -> kappa indefinido (nan), sem excecao
    assert k_deg != k_deg
    print(f"autoteste ok: po = {po:.2f}, kappa = {k:.4f} (esperado {(0.8 - pe) / (1 - pe):.4f})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--planilha", default=os.path.join("resultados", "auditoria", "amostra_auditoria.csv"))
    ap.add_argument("--saida", default=os.path.join("resultados", "auditoria", "concordancia_auditoria.md"))
    ap.add_argument("--autoteste", action="store_true")
    a = ap.parse_args()
    if a.autoteste:
        return autoteste()
    pares, ids, vazias, total = le(a.planilha)
    gab = None
    g = os.path.join(os.path.dirname(a.planilha), "amostra_auditoria_gabarito.csv")
    if os.path.isfile(g):
        with open(g, encoding="utf-8", newline="") as f:
            gab = list(csv.DictReader(f, delimiter=";"))
    L = relatorio(pares, ids, vazias, total, gab)
    with open(a.saida, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
