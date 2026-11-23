# -*- coding: utf-8 -*-
"""
gerar_tabelas.py -- item 10: gera, a partir do dump, as Tabelas III a VI do artigo e os numeros do texto, em resultados/tabelas.md.

  Tabela III  validacao contra dado real (TP/FN/FP/TN, paradas, rotulagem, deteccao, FP, precisao, IC95 de Wilson)
  Tabela IV   ablacao A-D
  Tabela V    verificacao formal (ESBMC): lida de c/resultado_verificacao.txt (a ultima execucao COMPLETA da suite; este script NAO roda o ESBMC)
  Tabela VI   residuo TEMPOTESTE - duracao prevista pelo modelo do CLP, por grupo de falha
  Numeros do texto: saida integral de analise_dumps.relatorio (origem dos FP, divisao temporal, fronteiras, faixas, TEMPOTESTE negativos)

O cabecalho traz o SHA-256 do dump, a versao do ESBMC encontrada e a do Python. Nenhum numero e digitado a mao: tudo sai do dump (e do arquivo de resultado do ESBMC).

Uso:  python gerar_tabelas.py --sql dump_sintetico.sql [--saida resultados] [--esbmc caminho/esbmc.exe]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import platform
import re
import statistics
import subprocess
import sys

import analise_dumps as A
import validar_modelo_clp as M
import relatorios_lote as R

AQUI = os.path.dirname(os.path.abspath(__file__))
ESBMC_ABS = ""


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def versao_esbmc(explicito=None):
    cands = [explicito, os.environ.get("ESBMC"), os.path.join(AQUI, "..", "..", "..", "..", "..", "ESBMC", "release", "bin", "esbmc.exe"), ESBMC_ABS]
    import shutil
    cands.append(shutil.which("esbmc"))
    for c in cands:
        if c and os.path.isfile(c):
            try:
                r = subprocess.run([c, "--version"], capture_output=True, text=True, timeout=30)
                return f"{(r.stdout or r.stderr).strip().splitlines()[0]}  ({c})"
            except Exception as e:  # noqa: BLE001
                return f"erro ao executar {c}: {e}"
    return "ESBMC nao encontrado (a Tabela V vem do arquivo de resultado ja existente)"


def tabela_v():
    p = os.path.join(AQUI, "c", "resultado_verificacao.txt")
    if not os.path.isfile(p):
        return ["(c/resultado_verificacao.txt nao encontrado)"]
    t = open(p, encoding="utf-8", errors="replace").read()
    cab = t.splitlines()[0] if t else ""
    blocos = re.split(r"={20,}\n== ", t)[1:]
    L = [f"Fonte: `c/resultado_verificacao.txt` — {cab.lstrip('# ').strip()}", "",
         "| passo | propriedades (falhas / total) | tempo de parede (s) |", "|---|---|---|"]
    tot = tem = 0
    for b in blocos:
        titulo = b.splitlines()[0].strip(" =")
        m = re.search(r"\*\* (\d+) of (\d+) properties failed", b)
        tm = re.search(r"-- tempo: (\d+)s", b)
        if m:
            tot += int(m.group(2))
            tem += int(tm.group(1)) if tm else 0
        L.append(f"| {titulo} | {m.group(1) + ' / ' + m.group(2) if m else '—'} | {tm.group(1) if tm else '—'} |")
    L.append(f"| **soma** | — / {tot} | {tem} |")
    return L


def arquivos_provados():
    """SHA-256 do nucleo e dos harnesses: ancora a Tabela V no codigo exato que o ESBMC verificou."""
    c = os.path.join(AQUI, "c")
    nomes = ["monitor_core.c", "monitor_core.h", "diferencial.c"] + sorted(f for f in os.listdir(c) if f.startswith("harness_") and f.endswith(".c"))
    return [f"| `c/{n}` | `{sha256(os.path.join(c, n))[:16]}…` |" for n in nomes if os.path.isfile(os.path.join(c, n))]


def tabela_mutacao():
    import csv
    p = os.path.join(AQUI, "resultados", "mutacao", "mutacao_consolidada_v19.csv")
    if not os.path.isfile(p):
        return ["(resultados/mutacao/mutacao_consolidada_v19.csv nao encontrado: rode mutacao.py e consolida_mutacao.py)"]
    with open(p, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    por = {}
    for r in rows:
        por.setdefault(r["funcao"], []).append(r["veredito"])
    L = ["| função | mutantes | mortos | sobreviventes | sem conclusão | taxa de mortes |", "|---|---|---|---|---|---|"]
    tot = [0, 0, 0, 0]
    for fun, vs in sorted(por.items()):
        m, sv, sc = vs.count("MORTO"), vs.count("SOBREVIVENTE"), vs.count("SEM_VEREDITO") + vs.count("INVALIDO")
        tot = [tot[0] + len(vs), tot[1] + m, tot[2] + sv, tot[3] + sc]
        L.append(f"| `{fun}` | {len(vs)} | {m} | {sv} | {sc} | {100*m/(m+sv):.1f}% |".replace(".", ",") if m + sv else f"| `{fun}` | {len(vs)} | {m} | {sv} | {sc} | — |")
    L.append(f"| **total** | {tot[0]} | {tot[1]} | {tot[2]} | {tot[3]} | {100*tot[1]/max(1, tot[1]+tot[2]):.1f}% |".replace(".", ","))
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--saida", default="resultados")
    ap.add_argument("--esbmc", default=None)
    args = ap.parse_args()
    D = A.carregar(args.sql, args.id_receita)
    out, cal = A.avaliar_tudo(D)
    L = [f"# Tabelas do artigo geradas do dump — receita {args.id_receita}", "",
         f"- Gerado em: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
         f"- Dump: `{os.path.basename(args.sql)}` — SHA-256 `{sha256(args.sql)}` ({os.path.getsize(args.sql)/1e6:.1f} MB)",
         f"- ESBMC: {versao_esbmc(args.esbmc)}",
         f"- Python: {platform.python_version()} ({platform.platform()})",
         "- Calibração de φ9 com todos os ciclos (convenção do artigo v17); DADO_INVALIDO **não** é excluído aqui (mesmos números do artigo).", ""]
    tp, fn, fp, tn = A.conta(out, lambda f: True, False)
    stops = sum(c["stop"] and not c["cross"] for c in out)
    cross = sum(c["cross"] for c in out)
    L += ["## Tabela III — validação contra dado real", "", "| métrica | valor |", "|---|---|",
          f"| ciclos lidos (total) | {len(D['linhas'])} |", f"| verdadeiros positivos (TP) | {tp} |", f"| falsos negativos (violações reais) | {fn} |",
          f"| falsos positivos (FP) | {fp} |", f"| verdadeiros negativos (TN) | {tn} |", f"| paradas do operador (categoria própria) | {stops} |",
          f"| anomalia de rotulagem (categoria própria) | {cross} |"]
    for lab, k, n in (("taxa de detecção", tp, tp + fn), ("taxa de falso positivo", fp, fp + tn), ("precisão", tp, tp + fp)):
        lo, hi = A.wilson(k, n)
        L.append(f"| {lab} | {100*k/n:.2f}% [{100*lo:.2f}; {100*hi:.2f}] ({k}/{n}) |".replace(".", ","))
    L += ["", "## Tabela IV — ablação das condições", "", "| configuração | TP / FN | FP | detecção | positivos |", "|---|---|---|---|---|"]
    for lab, t in (("A. janelas, φ7, φ9 (sem φ2 e φ4)", A.conta(out, lambda f: not f.startswith("perda_"), True)),
                   ("B. A + φ2 e φ4 (P30, P60)", A.conta(out, lambda f: True, True)),
                   ("C. B com paradas do operador à parte", A.conta(out, lambda f: True, False)),
                   ("D. C sem φ9", A.conta(out, lambda f: f != "phi5", False))):
        a, b, c_, d = t
        L.append(f"| {lab} | {a} / {b} | {c_} | " + f"{100*a/(a+b):.1f}%".replace(".", ",") + f" | {a+b} |")
    try:
        import baseline_estat as BE
        resumo = BE.main(["--sql", args.sql, "--id-receita", args.id_receita, "--saida", args.saida, "--bootstrap", "2000"])
        L += ["", f"## Tabela III-b — linha de base, SPC robusto e teste pareado (corte cronológico {resumo['corte']}; sem dado inválido, paradas nem rotulagem cruzada)", "",
              "Conjunto de teste (calibração só no projeto):", "", R.CAB]
        for nm, m in resumo["teste"].items():
            L.append(R.linha_matriz(nm, m))
        L += ["", "Todos os ciclos (φ9 calibrada com todos, como no artigo):", "", R.CAB]
        for nm, m in resumo["total"].items():
            L.append(R.linha_matriz(nm, m))
        L += ["", "McNemar exato (monitor × limiares fixos): " + "; ".join(f"{r[0]}/{r[3].replace('_', ' ')}: só monitor {r[4]}, só limiares {r[5]}, p = {r[8]}"
                                                                              for r in resumo["mcnemar"] if r[2] == "limiares fixos"),
              f"SPC ingênuo: {resumo['fp_spc_ingenuo_teste'][0]} FP em {resumo['fp_spc_ingenuo_teste'][1]} ciclos sem falha do teste. Detalhes: `resultados/baselines/`."]
    except Exception as e:  # noqa: BLE001
        L += ["", f"## Tabela III-b — indisponível ({type(e).__name__}: {e})"]
    L += ["", "## Tabela V — verificação formal (ESBMC)", ""] + tabela_v()
    L += ["", "Arquivos verificados (SHA-256, 16 primeiros caracteres):", "", "| arquivo | SHA-256 |", "|---|---|"] + arquivos_provados()
    L += ["", "## Tabela VII — mutação do núcleo (consolidada; `resultados/mutacao/`)", ""] + tabela_mutacao()
    pool = {}
    for c in out:
        if c["cross"]:
            continue
        par = c["par_d"]
        if not c["falha"]:
            pool.setdefault("Ciclos aprovados", []).append(c["tt"] - M.previsto_aprovado(par))
        else:
            cod = D["falhas"].get(c["idf"], {}).get("codigo")
            if cod in M._COD_PASSO:
                for g, cs in A.GRUPOS_VI.items():
                    if cod in cs:
                        pool.setdefault(g, []).append(c["tt"] - M.previsto_falha(par, M._COD_PASSO[cod]))
    L += ["", "## Tabela VI — resíduo: TEMPOTESTE real − duração prevista pelo modelo do CLP (s)", "", "| grupo | n | mediana | p10 | p90 |", "|---|---|---|---|---|"]
    for g in list(A.GRUPOS_VI) + ["Ciclos aprovados"]:
        v = pool.get(g, [])
        if v:
            L.append(f"| {g} | {len(v)} | {statistics.median(v):.1f} | {M._pct(v, .10):.1f} | {M._pct(v, .90):.1f} |".replace(".", ","))
    a_ = pool.get("Falha em P20/P30", [])
    L.append(f"\nP20/P30 com resíduo entre 0 e 3 s: {sum(0 <= r <= 3 for r in a_)}/{len(a_)}")
    linhas_texto = []
    A.relatorio(f"DUMP: {os.path.basename(args.sql)}", D, out, cal, linhas_texto.append)
    L += ["", "## Números do texto (saída integral de `analise_dumps.relatorio`)", "", "```", *linhas_texto, "```", ""]
    os.makedirs(args.saida, exist_ok=True)
    caminho = os.path.join(args.saida, "tabelas.md")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"gravado {caminho}")


if __name__ == "__main__":
    sys.exit(main())
