# -*- coding: utf-8 -*-
"""rodar_liveness.py -- Fase 6: roda o ESBMC sobre c/modelo_clp.c + c/monitor_buchi.c e gera as tabelas e o grafico.

    python rodar_liveness.py --esbmc <esbmc.exe> [--workers 3] [--timeout 900] [--so-doc]

Grupos de execucao (cada linha = uma chamada do ESBMC; resultado ESPERADO vem do espelho em Python, liveness_clp.py):
  A  provas do modelo ORIGINAL (entradas livres, premissa F1): monitor == rastreador independente, veredito so ⊤p/⊥p, A1 sem ⊥p persistente
  B  o mesmo SEM a premissa F1: A1 falha no P42 (o CLP nao tem timeout nesse passo)
  C  MUTANTES: retira a transicao timeout->alarme de um passo (um por passo de condicao); K minimo vem da busca em largura do espelho
  D  oscilacao: veredito no fim de K scans do ciclo nominal (cenario determinista) e sondas de alcancabilidade (entradas livres)
  E  cenarios sem condicao em P50 / sem liberacao em P42 e falha em P50, original x mutante de P50
Saidas: resultados/liveness_clp.csv, docs/tabela_liveness_clp.md (texto de docs/texto_liveness_clp.md incluido), docs/liveness_oscilacao.png.
Memoria de pico medida com psutil (como varredura_k.py). O codigo de c/ NAO e alterado: tudo e feito com -D na linha de comando.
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

import liveness_clp as L

AQUI = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(AQUI, "c")
CSV_SAIDA = os.path.join(AQUI, "resultados", "liveness_clp.csv")
TABELA = os.path.join(AQUI, "docs", "tabela_liveness_clp.md")
GRAFICO = os.path.join(AQUI, "docs", "liveness_oscilacao.png")
TEXTO = os.path.join(AQUI, "docs", "texto_liveness_clp.md")
ARQS = ["modelo_clp.c", "monitor_buchi.c"]
ROT = L.ROTULO_B4
CAMPOS = ["grupo", "id", "descricao", "k", "opcoes", "esperado", "obtido", "confere", "tempo_s", "mem_mb", "detalhe"]


def acha_esbmc(arg):
    for cand in (arg, os.environ.get("ESBMC"), shutil.which("esbmc")):
        if cand and os.path.isfile(cand):
            return cand
    sys.exit("ERRO: ESBMC nao encontrado. Use --esbmc <caminho> ou defina a variavel ESBMC (nao invento resultado).")


def _arvore_rss(proc):
    try:
        return sum(p.memory_info().rss for p in [proc] + proc.children(recursive=True) if p.is_running())
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return 0


def _mata(proc):
    try:
        for ch in proc.children(recursive=True):
            ch.kill()
        proc.kill()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass


def roda(esbmc, defs, k, unwind, timeout, extra=(), mem_gb=4.0):
    """Uma chamada do ESBMC. Devolve dict(tempo_s, mem_mb, estado, falhas, msgs, detalhe). estado: OK / falha / TO / MO / UNW / ERRO."""
    cmd = [esbmc] + ARQS + list(defs) + [f"-DK={k}", "--unwind", str(unwind)] + list(extra)
    fd, arq = tempfile.mkstemp(prefix="lv_", suffix=".txt")
    os.close(fd)
    t0, pico, motivo = time.time(), 0, None
    with open(arq, "w", encoding="utf-8", errors="replace") as fo:
        p = subprocess.Popen(cmd, cwd=C, stdout=fo, stderr=subprocess.STDOUT)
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
    os.remove(arq)
    r = dict(tempo_s=round(seg, 1), mem_mb=round(pico / 1024 ** 2), estado="", falhas=[], detalhe="")
    if motivo:
        r.update(estado=motivo, detalhe=f"passou de {timeout} s" if motivo == "TO" else f"passou de {mem_gb} GB")
        return r
    falhas = re.findall(r"FAILED\s+\[[^\]]+\]\s+line\s+\d+\s+([^\n]+)", out)
    m = re.search(r"\*\* (\d+) of (\d+) properties failed", out)
    if not falhas:   # sem --multi-property o ESBMC para na primeira violacao
        falhas = [x.strip() for x in re.findall(r"Violated property:\s*\n\s*file \S+ line \d+[^\n]*\n\s*([^\n]+)", out)]
    r["falhas"] = [f.strip() for f in falhas]
    if "unwinding assertion" in out and "VERIFICATION FAILED" in out and not r["falhas"]:
        r["estado"] = "UNW"
    elif r["falhas"] or "VERIFICATION FAILED" in out:
        r["estado"], r["detalhe"] = "falha", "; ".join(r["falhas"][:3])
    elif "VERIFICATION SUCCESSFUL" in out or (m and int(m.group(1)) == 0):
        r["estado"] = "OK"
        if m:
            r["detalhe"] = f"{m.group(2)} propriedades, 0 falhas"
    else:
        r.update(estado="ERRO", detalhe=" ".join(out.strip().splitlines()[-2:])[:200])
    return r


def _veredito_de(falhas):
    """KIND=2: a propriedade 'VEREDITO=XX' que FALHA e a do veredito obtido."""
    nomes = {"TP": L.B4_OK_PRES, "BP": L.B4_VIOL_PRES, "T": L.B4_OK_DEF, "B": L.B4_VIOL_DEF}
    for f in falhas:
        m = re.search(r"(?:VEREDITO|ALCANCA)=(\w+)", f)
        if m:
            return nomes[m.group(1)]
    return None


def _alcancados(falhas):
    nomes = {"TP": L.B4_OK_PRES, "BP": L.B4_VIOL_PRES, "T": L.B4_OK_DEF, "B": L.B4_VIOL_DEF}
    return {nomes[m.group(1)] for f in falhas for m in [re.search(r"ALCANCA=(\w+)", f)] if m}


MP = "--multi-property"
OVF = "--overflow-check"
KS_OSC = [1, 2, 3, 4, 8, 16, 24, 28, 29, 30, 36, 37, 38, 40, 48, 56]   # ciclo nominal: abre no scan 3, fecha no 29, reabre no 37 (P50 espera os 60 s do teste)
KS_SONDA = [2, 3, 4, 6, 8, 12, 16]
KS_PROVA = [4, 8, 12, 16, 20]


def monta_tarefas():
    T = []
    # A -- provas do original
    for k in KS_PROVA:
        T.append(dict(grupo="A", id="prova", descricao="original, entradas livres, premissa F1 (4 tipos de asserção)", k=k,
                      defs=["-DKIND=1"], extra=[OVF, MP], esperado="OK", tipo="estado"))
    # B -- sem F1
    for k, esp in ((9, "OK"), (L.menor_k_violacao(None, False), "falha")):
        T.append(dict(grupo="B", id="sem_F1", descricao="original SEM a premissa F1 (P42 sem timeout no CLP), só A1", k=k,
                      defs=["-DKIND=1", "-DSO_A1", "-DSEM_F1"], extra=[MP], esperado=esp, tipo="estado"))
    # C -- mutantes
    for p in L.PASSOS_COM_TIMEOUT:
        kmin = L.menor_k_violacao(p, True)
        for k, esp in ((kmin - 1, "OK"), (kmin, "falha")):
            T.append(dict(grupo="C", id=f"mut_P{p}", descricao=f"mutante: sem timeout→alarme em P{p} (T = {L.TEMPO[p]} scans), só A1", k=k,
                          defs=["-DKIND=1", "-DSO_A1", f"-DMUT_IDX=I_P{p}"], extra=[MP], esperado=esp, tipo="estado"))
    # D -- oscilacao
    for k in KS_OSC:
        esp = L.simula("nominal", k)[k]
        T.append(dict(grupo="D", id="oscila_nominal", descricao="ciclo nominal (cenário determinista), veredito no fim de K scans", k=k,
                      defs=["-DKIND=2", "-DCEN=0"], extra=[MP], esperado=ROT[esp], tipo="veredito", esp_v=esp))
    for k in KS_SONDA:
        esp = L.vereditos_alcancaveis(k)
        T.append(dict(grupo="D", id="sonda", descricao="sonda: vereditos alcançáveis no fim de K scans (entradas livres)", k=k,
                      defs=["-DKIND=3"], extra=[MP], esperado=" ".join(sorted(ROT[v] for v in esp)), tipo="sonda", esp_v=esp))
    # E -- cenarios
    for nome, cen, muts, ks in (("sem_condicao_50", 1, (None, 50), [8, 12, 16, 20, 24, 32, 40]),
                                ("sem_liberacao_42", 2, (None,), [8, 16, 40]),
                                ("falha_no_P50", 3, (None,), [8, 9, 13, 14])):
        for mut in muts:
            for k in ks:
                esp = L.simula(nome, k, sem_timeout=mut)[k]
                rot = "mutante P50" if mut else "original"
                T.append(dict(grupo="E", id=f"{nome}|{rot}", descricao=f"{nome}, {rot}", k=k,
                              defs=["-DKIND=2", f"-DCEN={cen}"] + ([f"-DMUT_IDX=I_P{mut}"] if mut else []), extra=[MP],
                              esperado=ROT[esp], tipo="veredito", esp_v=esp))
    return T


def executa(esbmc, t, timeout):
    unwind = t["k"] + 2
    r = roda(esbmc, t["defs"], t["k"], unwind, timeout, t["extra"])
    obtido, detalhe = r["estado"], r["detalhe"]
    if r["estado"] in ("falha", "OK") and t["tipo"] == "veredito":
        v = _veredito_de(r["falhas"])
        obtido = ROT.get(v, "?")
        confere = "sim" if v == t["esp_v"] else "NÃO"
    elif r["estado"] in ("falha", "OK") and t["tipo"] == "sonda":
        v = _alcancados(r["falhas"])
        obtido = " ".join(sorted(ROT[x] for x in v))
        confere = "sim" if v == t["esp_v"] else "NÃO"
    else:
        confere = "sim" if obtido == t["esperado"] else "NÃO"
    return dict(grupo=t["grupo"], id=t["id"], descricao=t["descricao"], k=t["k"], opcoes=" ".join(t["defs"] + t["extra"]),
                esperado=t["esperado"], obtido=obtido, confere=confere, tempo_s=r["tempo_s"], mem_mb=r["mem_mb"], detalhe=detalhe)


def grava_csv(linhas):
    os.makedirs(os.path.dirname(CSV_SAIDA), exist_ok=True)
    with open(CSV_SAIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(linhas)


def le_csv():
    with open(CSV_SAIDA, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["k"] = int(r["k"])
        r["tempo_s"] = float(r["tempo_s"])
        r["mem_mb"] = int(float(r["mem_mb"]))
    return rows


def grafico(linhas):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    N = 48
    series = [("ciclo nominal (original)", L.simula("nominal", N), "tab:blue", "nominal"),
              ("sem condição em P50, original", L.simula("sem_condicao_50", N), "tab:green", "sem_condicao_50|original"),
              ("sem condição em P50, mutante P50", L.simula("sem_condicao_50", N, sem_timeout=50), "tab:red", "sem_condicao_50|mutante P50")]
    fig, axs = plt.subplots(len(series), 1, figsize=(9, 5.2), sharex=True)
    for ax, (nome, v, cor, idc) in zip(axs, series):
        y = [1 if x == L.B4_OK_PRES else 0 for x in v]
        ax.step(range(len(y)), y, where="post", color=cor, lw=2)
        ax.fill_between(range(len(y)), y, step="post", alpha=.15, color=cor)
        if idc == "nominal":
            pts = [r for r in linhas if r["id"] == "oscila_nominal" and r["confere"] == "sim"]
        else:
            pts = [r for r in linhas if r["id"] == idc and r["confere"] == "sim"]
        ax.plot([r["k"] for r in pts], [1 if r["obtido"] == "⊤p" else 0 for r in pts], "k.", ms=7, label="confirmado no ESBMC")
        ax.set_yticks([0, 1], ["⊥p", "⊤p"])
        ax.set_ylim(-0.2, 1.25)
        ax.set_title(nome, fontsize=9, loc="left")
        ax.grid(alpha=.3)
    axs[0].legend(loc="upper right", fontsize=8)
    axs[-1].set_xlabel("k = número de scans (iterações do loop principal)")
    fig.suptitle("Veredito do monitor G(INÍCIO → F(FIM ∨ ALARME)) no fim de k scans", fontsize=10)
    fig.tight_layout()
    fig.savefig(GRAFICO, dpi=130)
    plt.close(fig)


def gera_doc(linhas, meta):
    def cel(x):
        return str(x).replace("|", "\\|")

    O = ["# Liveness no modelo do CLP (Fase 6)\n",
         f"*Gerado por `rodar_liveness.py` em {meta['data']} ({meta['esbmc']}; solver: {meta.get('solver', 'ver docs/resultado_solvers.md')}). Não editar à mão.*\n"]
    if os.path.isfile(TEXTO):
        O.append(open(TEXTO, encoding="utf-8").read().strip() + "\n")
    nomes = {"A": "A. Provas no modelo original", "B": "B. Sem a premissa F1", "C": "C. Mutantes (retirar timeout→alarme de um passo)",
             "D": "D. Oscilação ⊤p/⊥p por k", "E": "E. Cenários deterministas: original × mutante"}
    for g in "ABCDE":
        rs = [r for r in linhas if r["grupo"] == g]
        if not rs:
            continue
        O.append(f"## {nomes[g]}\n")
        O.append("| Execução | k | Esperado (espelho Python) | Obtido (ESBMC) | Confere | Tempo (s) | Mem. (MB) |")
        O.append("|---|---|---|---|---|---|---|")
        for r in rs:
            O.append(f"| {cel(r['descricao'])} | {r['k']} | {cel(r['esperado'])} | {cel(r['obtido'])} | {r['confere']} | {r['tempo_s']:g} | {r['mem_mb']} |")
        O.append("")
    O.append("![oscilação](liveness_oscilacao.png)\n")
    ruins = [r for r in linhas if r["confere"] != "sim"]
    O.append(f"**Conferência:** {len(linhas) - len(ruins)} de {len(linhas)} execuções iguais ao esperado" + ("." if not ruins else f"; DIFERENTES: {[(r['id'], r['k']) for r in ruins]}.") + "\n")
    os.makedirs(os.path.dirname(TABELA), exist_ok=True)
    with open(TABELA, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(O))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esbmc")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--so-doc", action="store_true", help="so regenera tabela e grafico a partir do CSV")
    ap.add_argument("--grupos", default="ABCDE")
    a = ap.parse_args()
    if a.so_doc:
        linhas = le_csv()
        meta = dict(data=time.strftime("%d/%m/%Y"), esbmc="ESBMC 8.5.0 (Linux)", solver=os.environ.get("SOLVER_DOC", "Bitwuzla 0.9.0 (resultados/liveness_clp_bitwuzla.csv); Z3 4.13.3 em resultados/liveness_clp_z3.csv"))
    else:
        esbmc = acha_esbmc(a.esbmc)
        ver = subprocess.run([esbmc, "--version"], capture_output=True, text=True).stdout.strip().split("\n")[0]
        tarefas = [t for t in monta_tarefas() if t["grupo"] in a.grupos]
        print(f"{len(tarefas)} execucoes, {a.workers} em paralelo, timeout {a.timeout} s ({ver})", flush=True)
        linhas, lock = [], threading.Lock()

        def uma(t):
            r = executa(esbmc, t, a.timeout)
            with lock:
                linhas.append(r)
                print(f"[{len(linhas)}/{len(tarefas)}] {r['grupo']} {r['id']} k={r['k']}: esperado {r['esperado']} | obtido {r['obtido']} | {r['confere']} | {r['tempo_s']} s, {r['mem_mb']} MB", flush=True)
            return r

        # as mais pesadas primeiro (K grande), para nao deixar um worker sozinho no fim
        tarefas.sort(key=lambda t: -t["k"])
        with cf.ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(uma, tarefas))
        ordem = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4}
        linhas.sort(key=lambda r: (ordem[r["grupo"]], r["id"], r["k"]))
        grava_csv(linhas)
        meta = dict(data=time.strftime("%d/%m/%Y"), esbmc=ver)
    grafico(linhas)
    gera_doc(linhas, meta)
    ruins = [r for r in linhas if r["confere"] != "sim"]
    print(f"\n{len(linhas) - len(ruins)}/{len(linhas)} iguais ao esperado; tabela: {TABELA}")
    sys.exit(0 if not ruins else 1)


if __name__ == "__main__":
    main()
