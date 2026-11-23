# -*- coding: utf-8 -*-
"""
testa_fronteira_real32.py -- item 5: a hipotese do arredondamento na fronteira de MAX.

Fato do dado: em ~3% das falhas "valor maximo atingido" o PV gravado e EXATAMENTE o MAX da receita, e nenhum ciclo sem falha le v = MAX.
O codigo do CLP compara em REAL (float32) e o banco grava PV com duas casas. Hipotese: "o CLP leu 6,004 e o banco gravou 6,00".
Este script NAO muda a convencao `v < MAX` do nucleo; so confere se a hipotese e compativel com o dado.

O que testa:
  1) Histograma dos PV gravados ao redor do limite (de -3 a +3 centesimos), separando ciclos reprovados (com falha da fase) e aprovados, para MAX e para MIN.
  2) Comparacao em float32 (numpy) do valor GRAVADO com o limite: se o gravado ja e igual ao limite em float32, a decisao do CLP nao pode ter vindo do valor gravado.
  3) Compatibilidade com tres modelos de gravacao (valor verdadeiro v do CLP -> PV gravado), com a regra do CLP fixa em "falha se v > MAX" e "falha se v < MIN":
       arredondar ao centesimo mais proximo; truncar (para baixo); e 'sem quantizacao' (o gravado e o verdadeiro).
     Cada modelo prediz se deveria haver FALHAS gravadas exatamente em MAX (lado alto) e em MIN (lado baixo) e APROVADOS gravados em MAX e em MIN.
Uso: python testa_fronteira_real32.py --sql dump_sintetico.sql [--saida resultados]
Requer numpy (so aqui; ver requirements-dev.txt).
"""
from __future__ import annotations

import argparse
import collections
import os

import numpy as np

import analise_dumps as A
import receita_sql
import validar_dados_reais as V

FASE_POR_DEZENA = {20: "P20", 50: "P50", 70: "P70", 80: "P80", 90: "P90"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    D = A.carregar(args.sql, args.id_receita)
    out, _ = A.avaliar_tudo(D)

    # falhas de limite por fase: (fase, 'MAX'|'MIN') -> lista de (ciclo, limite, pv)
    bins_fail = {"MAX": collections.Counter(), "MIN": collections.Counter()}
    bins_ok = {"MAX": collections.Counter(), "MIN": collections.Counter()}
    casos_max_igual = []
    n_fail = {"MAX": 0, "MIN": 0}
    n_ok_ciclos = 0
    for c in out:
        if c["cross"] or c["stop"] or c["invalido"]:
            continue
        pv = V.parse_valores_pv(c["valores"])
        par = c["par_d"]
        if c["falha"]:
            info = D["falhas"].get(c["idf"], {})
            desc = info.get("descricao", "").upper()
            cod = info.get("codigo")
            fase = FASE_POR_DEZENA.get((cod // 10) * 10 if cod is not None else None)
            lado = "MAX" if "MAXIMO" in desc else "MIN" if "MINIMO" in desc else None
            if lado is None or fase is None or fase not in pv or fase not in par or "min" not in par[fase]:
                continue
            lim = par[fase]["max" if lado == "MAX" else "min"]
            k = round((pv[fase] - lim) * 100)
            bins_fail[lado][k] += 1
            n_fail[lado] += 1
            if lado == "MAX" and k == 0:
                casos_max_igual.append((c["id"], c["proc"], c["dt"], fase, lim, pv[fase]))
        else:
            n_ok_ciclos += 1
            for fase in receita_sql.fases_com_janela(par):
                if fase in pv:
                    for lado, lim in (("MAX", par[fase]["max"]), ("MIN", par[fase]["min"])):
                        k = round((pv[fase] - lim) * 100)
                        if -3 <= k <= 3:
                            bins_ok[lado][k] += 1

    L = [f"# Fronteira de MAX: a hipótese do arredondamento — receita {args.id_receita} ({os.path.basename(args.sql)})", "",
         "Convenção do núcleo (`v < MAX`, MIN fechado) **não foi alterada**. Este relatório só confere a explicação.", "",
         f"Falhas de limite classificáveis: 'valor máximo atingido' = {n_fail['MAX']}; 'mínimo não atingido' = {n_fail['MIN']}. Ciclos aprovados: {n_ok_ciclos}.", "",
         "## 1. PV gravado relativo ao limite (em centésimos; 0 = exatamente o limite)", "",
         "| deslocamento | reprovados no lado MAX | aprovados no lado MAX (todas as fases com janela) | reprovados no lado MIN | aprovados no lado MIN |", "|---|---|---|---|---|"]
    for k in range(-3, 4):
        L.append(f"| {k:+d} | {bins_fail['MAX'].get(k, 0)} | {bins_ok['MAX'].get(k, 0)} | {bins_fail['MIN'].get(k, 0)} | {bins_ok['MIN'].get(k, 0)} |")
    L += ["", f"Falhas 'máximo' acima de +3: {sum(v for k, v in bins_fail['MAX'].items() if k > 3)}; 'mínimo' abaixo de −3: {sum(v for k, v in bins_fail['MIN'].items() if k < -3)}.", ""]

    # 2) float32
    f32_igual = 0
    for (_i, _p, _d, _fase, lim, pvv) in casos_max_igual:
        f32_igual += bool(np.float32(pvv) == np.float32(lim))
    L += ["## 2. Comparação em float32 do valor gravado", "",
          f"Dos {len(casos_max_igual)} ciclos reprovados por 'máximo' com PV gravado == MAX, **{f32_igual}** têm `float32(PV) == float32(MAX)` (a mesma representação). "
          "Se o CLP tivesse comparado o valor gravado, a comparação `>` daria falso e o ciclo não reprovaria; logo o valor que o CLP viu não é o gravado (compatível com a hipótese: "
          "o valor lido tem mais casas e o banco só guarda duas).", ""]
    if casos_max_igual:
        L += ["| ID_RESULTADO | circuito | data | fase | MAX | PV gravado |", "|---|---|---|---|---|---|"]
        for (i, p, d, fase, lim, pvv) in casos_max_igual:
            L.append(f"| {i} | {'dianteiro' if p == '1' else 'traseiro'} | {d} | {fase} | {lim:.2f} | {pvv:.2f} |")
        L.append("")

    # 3) modelos de gravacao
    fmax0 = bins_fail["MAX"].get(0, 0)
    fmin0 = bins_fail["MIN"].get(0, 0)
    omax0 = bins_ok["MAX"].get(0, 0)
    omin0 = bins_ok["MIN"].get(0, 0)
    L += ["## 3. Compatibilidade com modelos de gravação", "",
          "Regra do CLP fixa: reprova se v > MAX ou v < MIN (valor verdadeiro v). O que cada modelo de gravação prediz **qualitativamente** para o deslocamento 0:", "",
          "| modelo de gravação | reprovados em MAX | aprovados em MAX | reprovados em MIN | aprovados em MIN |", "|---|---|---|---|---|",
          "| arredondar ao centésimo mais próximo | sim (v ∈ (MAX, MAX+0,005]) | **sim** (v ∈ [MAX−0,005, MAX]) | **sim** (v ∈ [MIN−0,005, MIN)) | sim (v ∈ [MIN, MIN+0,005]) |",
          "| truncar para baixo | sim (v ∈ (MAX, MAX+0,01)) | só se v = MAX exato | **não** (v < MIN grava ≤ MIN−0,01) | sim (v ∈ [MIN, MIN+0,01)) |",
          "| sem quantização | não (v = MAX não reprova) | só v = MAX exato | não | só v = MIN exato |",
          f"| **observado** | **{fmax0}** | **{omax0}** | **{fmin0}** | **{omin0}** |", ""]
    comp_round = (fmax0 > 0 and omax0 > 0 and fmin0 > 0)
    comp_trunc = (fmax0 > 0 and fmin0 == 0)
    L += ["Leitura:",
          f"- Arredondamento ao mais próximo prevê reprovados em **ambos** os lados (MAX e MIN) e aprovados em MAX; observado: reprovados em MAX = {fmax0}, em MIN = {fmin0}, aprovados em MAX = {omax0} → "
          f"{'compatível' if comp_round else 'NÃO compatível'}.",
          f"- Truncamento para baixo prevê reprovados em MAX, nenhum reprovado gravado em MIN e (quase) nenhum aprovado gravado em MAX → "
          f"{'compatível com o observado' if comp_trunc and omax0 == 0 else 'não totalmente compatível' if comp_trunc else 'NÃO compatível'}.",
          "- **O que isto não decide:** o dado não mostra o valor verdadeiro; o truncamento (ou outra quantização que desloque o valor para baixo) é só o modelo mais simples compatível, "
          "e o mesmo padrão assimétrico pode vir de o CLP guardar o PV em um registrador antes da última atualização do passo. Se os 16 casos vêm de poucas revisões ou de uma fase só, "
          "isso também enfraquece a explicação genérica de quantização; ver a tabela acima.", ""]
    import math
    lam = sum(bins_ok["MAX"].get(k, 0) for k in (-1, -2, -3)) / 3.0
    todos_inteiros = all(abs(lim - round(lim)) < 1e-9 for (_i, _p, _d, _f, lim, _v) in casos_max_igual)
    L += ["## 4. Evidência quantitativa (grosseira)", "",
          f"- Aprovados gravados a 1, 2 e 3 centésimos **abaixo** de MAX: média de {lam:.1f} por centésimo. Sob arredondamento ao mais próximo, esperaríamos algo parecido "
          f"em deslocamento 0; a chance de ver 0 com média {lam:.1f} (Poisson) é {math.exp(-lam):.3f}. É um indício moderado, não uma prova: a densidade perto de MAX é baixa e a conta supõe densidade plana.",
          f"- Todos os {len(casos_max_igual)} limites MAX dos casos são números inteiros ({', '.join(sorted({f'{l:g}' for (*_, l, _v) in casos_max_igual}))}): "
          f"{'sim' if todos_inteiros else 'não'}. Em float32 um inteiro dessa ordem é exato, então a hipótese não depende de o MAX ser (ou não) representável; "
          "depende de o valor lido pelo CLP ter casas além da segunda.",
          "- Fases: " + ", ".join(f"{k}: {v}" for k, v in collections.Counter(c[3] for c in casos_max_igual).items()) + ". Ambas são fases de valor de processo medido durante o passo; "
          "não foi verificado se P80 (carga) e P90 (teste hidráulico) gravam o PV com a mesma resolução.", ""]
    por_fase = collections.Counter((fase) for (_i, _p, _d, fase, _l, _v) in casos_max_igual)
    por_rev = collections.Counter((c[0]) for c in casos_max_igual)
    L += [f"Casos com PV = MAX por fase: {dict(por_fase)}.", ""]
    d = os.path.join(args.saida, "fronteira")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "fronteira_real32.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
