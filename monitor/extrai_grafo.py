# -*- coding: utf-8 -*-
"""
extrai_grafo.py -- item 11: extrai das redes "PASSO nnn" da listagem do CLP (PDF exportado do TIA Portal) as arestas nnn -> xxx e as compara com o
grafo de plc_model.py (fonte do phi10), apontando a pagina de origem de cada diferenca.

Metodo: o texto de cada pagina vem do PDF na ordem em que o TIA o exporta (diagrama LAD "achatado"). Percorre-se as paginas indicadas; cada ocorrencia de
`Network k: PASSO nnn - NOME` abre a rede do passo nnn; dentro dela, cada `"A0_CAB_PASSO_xxx".TurnActive` e tratado como uma ARESTA nnn -> xxx (xxx != nnn).
Isto replica o metodo descrito em plc_model.py ("cada A?_CAB_PASSO_xxx.TurnActive e uma aresta nnn -> xxx"), mas por script reprodutivel.

LIMITES (honestos): o PDF perde a estrutura do diagrama (contatos e bobinas viram uma lista de tokens). `TurnActive` pode aparecer tanto para ativar o proximo passo quanto em
logica de reset/aborto; por isso a comparacao com plc_model.py mostra as diferencas em vez de afirmar que o grafo "esta certo". Uma diferenca pode ser aresta nao
modelada OU token de outra funcao; a pagina e o trecho ajudam a decidir a mao.

Uso:
  python extrai_grafo.py --pdf "listagem_clp.pdf" [--saida resultados]
        FC1 (A0, frontal) paginas 258-272; FC18 (A1, traseira) paginas 600-614 (ajustaveis com --a0 258-272 --a1 600-614).
Requer pymupdf (pip install pymupdf) ou o utilitario `pdftotext` no PATH. Sem nenhum dos dois, o script so imprime essa mensagem.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys

import plc_model as plc

RE_REDE = re.compile(r"Network\s+(\d+):\s*PASSO\s+(\d+)")


def texto_paginas(pdf, ini, fim):
    """Lista [(pagina, texto)] de ini..fim (1-based)."""
    try:
        import pymupdf
        d = pymupdf.open(pdf)
        return [(p, d[p - 1].get_text()) for p in range(ini, fim + 1)]
    except ImportError:
        exe = shutil.which("pdftotext")
        if not exe:
            sys.exit("ERRO: instale pymupdf (pip install pymupdf) ou coloque o pdftotext no PATH.")
        out = []
        for p in range(ini, fim + 1):
            r = subprocess.run([exe, "-f", str(p), "-l", str(p), "-layout", pdf, "-"], capture_output=True, text=True)
            out.append((p, r.stdout))
        return out


def extrai(paginas, prefixo):
    """-> (arestas {(a, b): [paginas]}, redes {passo: [paginas]}). prefixo: 'A0' ou 'A1'."""
    re_tok = re.compile(r'"%s_CAB_\s*PASSO_(\d+)"\.\s*TurnActive' % prefixo)
    atual = None
    arestas, redes = {}, {}
    for pagina, texto in paginas:
        # percorre o texto da pagina em ordem, trocando de rede nas ocorrencias de "Network k: PASSO nnn"
        pos = 0
        marcas = [(m.start(), int(m.group(2))) for m in RE_REDE.finditer(texto)]
        marcas.append((len(texto), None))
        trechos = []
        if marcas[0][0] > 0:
            trechos.append((atual, texto[:marcas[0][0]]))
        for (a, passo), (b, _) in zip(marcas, marcas[1:]):
            atual = passo
            trechos.append((passo, texto[a:b]))
        for passo, trecho in trechos:
            if passo is None:
                continue
            redes.setdefault(passo, set()).add(pagina)
            for m in re_tok.finditer(trecho):
                xxx = int(m.group(1))
                if xxx != passo:
                    arestas.setdefault((passo, xxx), set()).add(pagina)
    return arestas, redes


def compara(nome, circuito, arestas, redes):
    modelo = set(plc.arestas_clp(circuito, com_emergencia=False))
    extraidas = set(arestas)
    L = [f"## {nome} — circuito {circuito}", "",
         f"Redes `PASSO nnn` encontradas: {len(redes)} ({', '.join(str(p) for p in sorted(redes))}).",
         f"Arestas extraídas: {len(extraidas)}; arestas em `plc_model.py` ({circuito}): {len(modelo)}; em comum: {len(extraidas & modelo)}.", ""]
    so_pdf = sorted(extraidas - modelo)
    so_modelo = sorted(modelo - extraidas)
    L += [f"### No PDF e **não** no modelo ({len(so_pdf)})", ""]
    L += ([f"- {a} → {b} (páginas {', '.join(str(p) for p in sorted(arestas[(a, b)]))})"
           + (" — parte de um passo que o modelo registra como NUNCA ATIVADO (`PASSOS_NUNCA_ATIVADOS`)" if a in plc.PASSOS_NUNCA_ATIVADOS else "")
           for a, b in so_pdf] or ["- nenhuma"])
    entram = sorted((a, b) for a, b in extraidas if b in plc.PASSOS_NUNCA_ATIVADOS)
    L += ["", f"Arestas extraídas que **entram** em passos nunca ativados ({sorted(plc.PASSOS_NUNCA_ATIVADOS)}): {entram if entram else 'nenhuma'}"
          " — se nenhuma rede leva a esses passos, as arestas que saem deles são código morto, e o modelo está coerente em não incluí-las."]
    L += ["", f"### No modelo e **não** extraídas do PDF ({len(so_modelo)})", ""]
    L += ([f"- {a} → {b}" + (" (aresta de desvio)" if (a, b) in plc.ARESTAS_DESVIO else " (nominal)" if (a, b) in plc.ARESTAS_NOMINAIS else " (extra do circuito)") for a, b in so_modelo] or ["- nenhuma"])
    L.append("")
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--a0", default="258-272")
    ap.add_argument("--a1", default="600-614")
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    if not os.path.isfile(args.pdf):
        sys.exit(f"PDF nao encontrado: {args.pdf} (entregue so o esqueleto; rode com o PDF da listagem do CLP)")
    L = ["# Extração do grafo de transições da listagem do CLP (PDF) × `plc_model.py`", "",
         f"PDF: `{os.path.basename(args.pdf)}`. Método e limites no cabeçalho de `extrai_grafo.py`: o PDF achata o diagrama LAD em uma lista de tokens; "
         "toda ocorrência de `TurnActive` de outro passo dentro da rede `PASSO nnn` foi contada como aresta, sem distinguir ativação de reset.", ""]
    for nome, rng, pref, circ in (("FC1 CABEÇOTE_SEQUENCIA_A0", args.a0, "A0", "frontal"), ("FC18 CABEÇOTE_SEQUENCIA_A1", args.a1, "A1", "traseira")):
        ini, fim = (int(x) for x in rng.split("-"))
        ar, redes = extrai(texto_paginas(args.pdf, ini, fim), pref)
        L += compara(f"{nome}, páginas {ini}–{fim}", circ, ar, redes)
    d = os.path.join(args.saida, "grafo")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extracao_grafo.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
