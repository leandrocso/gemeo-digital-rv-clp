# -*- coding: utf-8 -*-
"""
varredura_k.py -- Fase 5: VARREDURA DO LIMITE k (MAX_N / MAX_E) das provas ESBMC, no estilo das Tabelas 3 e 5 de Morse et al. (SoSyM 2013).

Para cada propriedade representativa (uma por classe) roda o harness com o traco limitado a k registros, para varios k, e mede tempo e
memoria de pico. Paralelo com a engenharia mecanica: e o ensaio de resistencia com carga crescente; o ESBMC prova "para todo traco de ate k
registros", e a pergunta e ate que k a prova chega antes de estourar o tempo (TO) ou a memoria (MO).

Como funciona: copia c/*.c e c/*.h para uma pasta temporaria, troca `#define MAX_N <n>` (e MAX_E) pelo k, ajusta --unwind (k + folga, como na suite) e roda
o ESBMC com as MESMAS opcoes da suite (--overflow-check, --nan-check exceto nos de prazo, --multi-property). Os harnesses originais NAO sao alterados.
Resultado de cada execucao:
  OK     VERIFICATION SUCCESSFUL (todas as propriedades passaram)
  falha  alguma propriedade falhou
  TO     passou do timeout (padrao 900 s = 15 min, regra 7)
  MO     passou do limite de memoria (padrao 4 GB de memoria residente, medido por psutil; o Windows nao tem ulimit)
  UNW    "unwinding assertion": o --unwind nao cobre o k (erro da varredura, nao da propriedade)
Depois do primeiro TO/MO de uma propriedade, os k maiores nao sao executados (ficam "n/r"): sao ao menos tao dificeis.
Tambem varre os mutantes M1 (perda) e M3 (aresta invalida em phi10), de mutantes/rodar_mutantes.py, em varios k: a deteccao depende de k.

Uso: python varredura_k.py --esbmc <esbmc.exe> [--workers 3] [--timeout 900] [--mem-gb 4] [--so janela,phi5] [--ks 16,22] [--merge] [--sem-mutantes] [--so-doc]
Saidas: resultados/varredura_k.csv, docs/tabela_varredura_k.md e docs/varredura_k_tempo.png. --so-doc regenera tabela e grafico a partir do CSV.
Os tempos dependem do numero de workers (as provas disputam o processador); o cabecalho da tabela registra isso.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import psutil

AQUI = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(AQUI, "c")
CSV_SAIDA = os.path.join(AQUI, "resultados", "varredura_k.csv")
TABELA = os.path.join(AQUI, "docs", "tabela_varredura_k.md")
GRAFICO = os.path.join(AQUI, "docs", "varredura_k_tempo.png")
sys.path.insert(0, os.path.join(AQUI, "mutantes"))

CORE = ["monitor_core.c"]
# id -> configuracao. macros: o que trocar por k; unwind(k): --unwind necessario; nan: usa --nan-check (como a suite).
PROPS = [
    dict(id="janela", classe="safety com guarda", art="φ1/φ3/φ5/φ6", harness="harness_janela.c", files=CORE, macros=["MAX_N"], defs=[],
         ks=[2, 4, 8, 12, 16, 22], unwind=lambda k: k + 2, nan=True),
    dict(id="perda", classe="safety com guarda", art="φ2/φ4", harness="harness_perda.c", files=CORE, macros=["MAX_N"], defs=[],
         ks=[2, 4, 8, 12, 16, 22], unwind=lambda k: k + 2, nan=True),
    dict(id="phi4_compl", classe="resposta com prazo", art="φ8 (completude)", harness="harness_phi4_completude.c", files=CORE, macros=["MAX_N"], defs=[],
         ks=[2, 4, 8, 12, 16], unwind=lambda k: max(k, 24) + 3, nan=False),
    dict(id="phi5", classe="resposta com prazo", art="φ9", harness="harness_phi5.c", files=CORE, macros=["MAX_N"], defs=[],
         ks=[2, 4, 8, 12, 16, 22], unwind=lambda k: k + 2, nan=True),
    dict(id="transicoes", classe="safety com guarda", art="φ10 (MAX_N = MAX_E = k)", harness="harness_transicoes.c", files=CORE, macros=["MAX_N", "MAX_E"], defs=[],
         ks=[2, 4, 6, 8, 12], unwind=lambda k: 2 * k + 2, nan=True),
    dict(id="phi6", classe="sequência", art="φ10S", harness="harness_phi6.c", files=CORE, macros=["MAX_N"], defs=[],
         ks=[2, 4, 8, 12, 16, 22], unwind=lambda k: k + 3, nan=True),
    dict(id="b4_phi8", classe="veredito B4 sobre φ8", art="φ8 (B4)", harness="harness_b4_traco.c", files=["veredito_b4.c"] + CORE, macros=[], defs=["-DQUAL=4"],
         macro_d="MAX_N", ks=[2, 3, 4, 6, 8], unwind=lambda k: max(10, k + 2), nan=False),
    dict(id="b4_phi9", classe="veredito B4 sobre φ9", art="φ9 (B4)", harness="harness_b4_traco.c", files=["veredito_b4.c"] + CORE, macros=[], defs=["-DQUAL=5"],
         macro_d="MAX_N", ks=[2, 3, 4, 6, 8], unwind=lambda k: max(10, k + 2), nan=False),
]
# mutantes varridos: id -> (configuracao base, ks)
MUT_VARRE = {"M1": ("perda", [1, 2, 4, 8, 16]), "M3": ("transicoes", [1, 2, 4, 8, 12])}
MAX_E_FIXO_M3 = 6        # no M3 so MAX_N varia; MAX_E fica no valor da suite


def acha_esbmc(arg):
    for cand in (arg, os.environ.get("ESBMC"), shutil.which("esbmc")):
        if cand and os.path.isfile(cand):
            return cand
    sys.exit("ERRO: ESBMC nao encontrado. Use --esbmc <caminho> ou defina a variavel ESBMC (nao invento resultado).")


def copia_c():
    tmp = tempfile.mkdtemp(prefix="vk_")
    for nome in os.listdir(C):
        if nome.endswith((".c", ".h")):
            shutil.copy2(os.path.join(C, nome), tmp)
    return tmp


def troca_macro(pasta, harness, nome, k):
    p = os.path.join(pasta, harness)
    with open(p, encoding="utf-8", newline="") as f:
        txt = f.read()
    novo, n = re.subn(rf"(?m)^#define {nome}\s+\d+", f"#define {nome} {k}", txt)
    if n != 1:
        raise ValueError(f"{harness}: `#define {nome}` aparece {n} vezes (precisa ser 1)")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(novo)


def _arvore_rss(proc):
    try:
        ps = [proc] + proc.children(recursive=True)
        return sum(p.memory_info().rss for p in ps if p.is_running())
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return 0


def _mata(proc):
    try:
        for ch in proc.children(recursive=True):
            ch.kill()
        proc.kill()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass


def roda(esbmc, pasta, cfg, k, unwind, timeout, mem_gb, defs_extra=()):
    cmd = [esbmc, cfg["harness"]] + cfg["files"] + list(cfg["defs"]) + list(defs_extra) + ["--unwind", str(unwind), "--overflow-check"] \
        + (["--nan-check"] if cfg["nan"] else []) + ["--multi-property"]
    arq = os.path.join(pasta, "saida.txt")
    t0 = time.time()
    pico, motivo = 0, None
    with open(arq, "w", encoding="utf-8", errors="replace") as fo:
        p = subprocess.Popen(cmd, cwd=pasta, stdout=fo, stderr=subprocess.STDOUT)
        ps = psutil.Process(p.pid)
        while p.poll() is None:
            pico = max(pico, _arvore_rss(ps))
            if time.time() - t0 > timeout:
                motivo = "TO"
            elif pico > mem_gb * 1024 ** 3:
                motivo = "MO"
            if motivo:
                _mata(ps)
                p.wait()
                break
            time.sleep(0.2)
    seg = time.time() - t0
    out = open(arq, encoding="utf-8", errors="replace").read()
    r = dict(k=k, unwind=unwind, tempo_s=round(seg, 1), mem_mb=round(pico / 1024 ** 2), total="", falhas="", detalhe="")
    if motivo:
        r.update(resultado=motivo, detalhe=(f"passou de {timeout} s" if motivo == "TO" else f"passou de {mem_gb} GB"))
        return r
    m = re.search(r"\*\* (\d+) of (\d+) properties failed", out)
    msgs = re.findall(r"Violated property:\s*\n\s*file (\S+) line (\d+)[^\n]*\n\s*([^\n]+)", out)
    if m:
        r["falhas"], r["total"] = int(m.group(1)), int(m.group(2))
    if any("unwinding assertion" in x[2] for x in msgs):
        r.update(resultado="UNW", detalhe="unwinding assertion: --unwind insuficiente para este k")
    elif m and int(m.group(1)) > 0:
        r.update(resultado="falha", detalhe=(f"{msgs[0][2].strip()} ({msgs[0][0]}:{msgs[0][1]})" if msgs else ""))
    elif m or "VERIFICATION SUCCESSFUL" in out:
        r.update(resultado="OK")
    else:
        r.update(resultado="ERRO", detalhe=" ".join(out.strip().splitlines()[-2:])[:200])
    return r


def cadeia(esbmc, cfg, ks, timeout, mem_gb, familia, rotulo, mutante=None, lock=None, linhas=None):
    """Roda os k em ordem crescente; depois do primeiro TO/MO, o resto vira n/r."""
    parou = None
    for k in ks:
        base = dict(familia=familia, id=rotulo, classe=cfg["classe"], art=cfg["art"], harness=cfg["harness"])
        if parou:
            linha = dict(base, k=k, unwind="", resultado="n/r", tempo_s="", mem_mb="", total="", falhas="", detalhe=f"{parou} em k menor")
        else:
            pasta = copia_c()
            try:
                if mutante:
                    from rodar_mutantes import aplica
                    aplica(pasta, mutante["arquivo"], mutante["antes"], mutante["depois"])
                for mac in cfg["macros"]:
                    troca_macro(pasta, cfg["harness"], mac, k if not (mutante and mac == "MAX_E") else MAX_E_FIXO_M3)
                defs_extra = [f"-D{cfg['macro_d']}={k}"] if cfg.get("macro_d") else []
                unwind = cfg["unwind"](k) if not (mutante and cfg["id"] == "transicoes") else 2 * max(k, MAX_E_FIXO_M3) + 2
                linha = dict(base, **roda(esbmc, pasta, cfg, k, unwind, timeout, mem_gb, defs_extra))
            finally:
                shutil.rmtree(pasta, ignore_errors=True)
            if linha["resultado"] in ("TO", "MO"):
                parou = linha["resultado"]
        with lock:
            linhas.append(linha)
            print(f"[{rotulo} k={k}] {linha['resultado']} {linha['tempo_s']} s {linha['mem_mb']} MB {linha['detalhe'][:60]}", flush=True)


def grava_csv(linhas):
    os.makedirs(os.path.dirname(CSV_SAIDA), exist_ok=True)
    campos = ["familia", "id", "classe", "art", "harness", "k", "unwind", "resultado", "tempo_s", "mem_mb", "total", "falhas", "detalhe"]
    with open(CSV_SAIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        w.writeheader()
        for l in sorted(linhas, key=lambda x: (x["familia"], x["id"], int(x["k"]))):
            w.writerow({c: l.get(c, "") for c in campos})


def le_csv():
    with open(CSV_SAIDA, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def grafico(linhas, timeout):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
    ids = []
    for l in linhas:
        if l["familia"] == "varredura" and l["id"] not in ids:
            ids.append(l["id"])
    for i in ids:
        pts = [l for l in linhas if l["familia"] == "varredura" and l["id"] == i and l["resultado"] in ("OK", "falha", "TO", "MO")]
        ks = [int(l["k"]) for l in pts]
        ts = [float(l["tempo_s"]) if l["resultado"] in ("OK", "falha") else float(timeout) for l in pts]
        linha, = axs[0].plot(ks, ts, "o-", label=i)
        for l in pts:
            if l["resultado"] in ("TO", "MO"):
                axs[0].plot([int(l["k"])], [float(timeout)], "x", color="red", markersize=11, mew=2)
    axs[0].axhline(timeout, color="red", ls=":", lw=1)
    axs[0].set_yscale("log"); axs[0].set_xlabel("limite k do traço (MAX_N)"); axs[0].set_ylabel("tempo (s), escala log")
    axs[0].set_title("Tempo × k (× = estourou o timeout ou a memória)"); axs[0].legend(fontsize=7, ncol=2); axs[0].grid(alpha=.3)
    for i in ids:
        pts = [l for l in linhas if l["familia"] == "varredura" and l["id"] == i and l["mem_mb"] not in ("", None)]
        axs[1].plot([int(l["k"]) for l in pts], [float(l["mem_mb"]) for l in pts], "o-", label=i)
    axs[1].set_xlabel("limite k do traço (MAX_N)"); axs[1].set_ylabel("memória de pico (MB)"); axs[1].set_title("Memória × k")
    axs[1].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(GRAFICO, dpi=140)
    plt.close(fig)


def gera_doc(linhas, meta):
    def cel(l):
        r = l["resultado"]
        if r in ("OK", "falha", "UNW", "ERRO"):
            return f"{float(l['tempo_s']):.0f}", r, f"{l['mem_mb']}"
        if r in ("TO", "MO"):
            return f"> {meta['timeout']}" if r == "TO" else f"{float(l['tempo_s']):.0f}", f"**{r}**", f"{l['mem_mb']}"
        return "—", "n/r", "—"
    L = ["# Varredura do limite k (MAX_N / MAX_E) — Fase 5\n",
         f"ESBMC 8.5.0/Z3, execução de {meta['inicio']}, {meta['workers']} provas em paralelo (os tempos incluem a disputa pelo processador), timeout {meta['timeout']} s e limite de memória "
         f"{meta['mem_gb']} GB por prova. Cada prova é o harness da suíte com o traço limitado a **k** registros (`#define MAX_N k`, e `MAX_E` em φ10) e `--unwind` ajustado; os harnesses originais não foram alterados. "
         "**OK** = todas as propriedades passaram; **falha** = alguma falhou; **TO** = passou do timeout; **MO** = passou do limite de memória; "
         "**n/r** = não rodado porque um k menor já deu TO/MO. Fonte: `resultados/varredura_k.csv`.\n",
         "Valores de k que coincidem com o da suíte: janela/perda/φ9 k = 8, φ10S k = 12, φ10 k = 6, φ8 (completude) k = 8, B4 k = 4.\n",
         "## 1. Tempo e resultado por propriedade e k\n",
         "| Propriedade | Classe | k | Tempo (s) | Resultado | Memória (MB) |", "|---|---|---|---|---|---|"]
    for l in sorted([x for x in linhas if x["familia"] == "varredura"], key=lambda x: (x["id"], int(x["k"]))):
        t, r, m = cel(l)
        L.append(f"| {l['art']} (`{l['harness']}`) | {l['classe']} | {l['k']} | {t} | {r} | {m} |")
    L.append("")
    L.append("![tempo e memória × k](varredura_k_tempo.png)\n")
    L.append("## 2. Detecção de mutantes em função de k\n")
    L.append("M1 (perda: `v > limite` vira `v >= limite`) e M3 (φ10 aceita a aresta inválida P30 → P20; só `MAX_N` varia, `MAX_E` = 6), de `docs/tabela_mutantes.md`.\n")
    L.append("| Mutante | k | Tempo (s) | Resultado | Propriedade que detectou |")
    L.append("|---|---|---|---|---|")
    for l in sorted([x for x in linhas if x["familia"] == "mutante"], key=lambda x: (x["id"], int(x["k"]))):
        t, r, _m = cel(l)
        res = {"falha": "**morto**", "OK": "**sobreviveu**"}.get(l["resultado"], r)
        L.append(f"| {l['id']} | {l['k']} | {t} | {res} | {l['detalhe'] or '—'} |")
    L.append("")
    if meta.get("texto"):
        L.append(meta["texto"])
    L.append("## Como repetir\n")
    L.append("```bash\npython varredura_k.py --esbmc <caminho do esbmc.exe> --workers 3 --timeout 900 --mem-gb 4\npython varredura_k.py --so-doc   # só regenera a tabela e o gráfico a partir do CSV\n```\n")
    with open(TABELA, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--esbmc")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--mem-gb", type=float, default=4.0)
    ap.add_argument("--so", default="", help="ids da varredura separados por virgula")
    ap.add_argument("--sem-mutantes", action="store_true")
    ap.add_argument("--so-doc", action="store_true")
    ap.add_argument("--inicio", default="")
    ap.add_argument("--ks", default="", help="substitui a lista de k das propriedades escolhidas em --so (ex. 16,22)")
    ap.add_argument("--merge", action="store_true", help="junta ao CSV existente: troca so as linhas (familia, id) rodadas agora")
    args = ap.parse_args()
    meta = dict(inicio=args.inicio or time.strftime("%d/%m/%Y"), workers=args.workers, timeout=args.timeout, mem_gb=int(args.mem_gb) if args.mem_gb == int(args.mem_gb) else args.mem_gb)
    texto_p = os.path.join(AQUI, "docs", "texto_varredura_k.md")
    if os.path.isfile(texto_p):
        meta["texto"] = open(texto_p, encoding="utf-8").read()
    if args.so_doc:
        linhas = le_csv()
        grafico(linhas, args.timeout)
        gera_doc(linhas, meta)
        print("regerado:", TABELA, GRAFICO)
        return 0
    esbmc = acha_esbmc(args.esbmc)
    from rodar_mutantes import MUTANTES
    lock, linhas = threading.Lock(), []
    tarefas = []
    for cfg in PROPS:
        if args.so and cfg["id"] not in args.so.split(","):
            continue
        tarefas.append((cfg, [int(x) for x in args.ks.split(",")] if args.ks else cfg["ks"], "varredura", cfg["id"], None))
    if not args.sem_mutantes:
        for mid, (base, ks) in MUT_VARRE.items():
            cfg = next(c for c in PROPS if c["id"] == base)
            mut = next(m for m in MUTANTES if m["id"] == mid)
            tarefas.append((cfg, ks, "mutante", mid, mut))
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        fs = [ex.submit(cadeia, esbmc, cfg, ks, args.timeout, args.mem_gb, fam, rot, mut, lock, linhas) for cfg, ks, fam, rot, mut in tarefas]
        for f in fs:
            f.result()
    if args.merge and os.path.isfile(CSV_SAIDA):
        novos = {(l["familia"], l["id"], str(l["k"])) for l in linhas}
        linhas = [l for l in le_csv() if (l["familia"], l["id"], str(l["k"])) not in novos] + linhas
    grava_csv(linhas)
    meta["inicio"] = args.inicio or meta["inicio"]
    grafico(linhas, args.timeout)
    gera_doc(linhas, meta)
    print(f"concluido em {time.time() - t0:.0f} s; {len(linhas)} linhas em {CSV_SAIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
