# -*- coding: utf-8 -*-
"""
mutacao.py -- item 9: mutacao automatica de c/monitor_core.c, verificada pelo ESBMC (BMC com as MESMAS opcoes e --unwind da suite rodar_verificacao.sh).

Gera mutantes de primeira ordem (uma mudanca por mutante) nas funcoes do nucleo e roda, para cada um, o(s) harness(es) da funcao mutada:
  MORTO         o ESBMC reprovou alguma propriedade (VERIFICATION FAILED) em algum harness da funcao;
  SOBREVIVENTE  todos os harnesses da funcao deram VERIFICATION SUCCESSFUL -- ou o mutante e EQUIVALENTE (o mesmo comportamento) ou a prova nao o enxerga (lacuna);
                nao ha como decidir sozinho: os sobreviventes sao listados para inspecao manual;
  SEM VEREDITO  estourou o tempo de um harness e nenhum outro matou;   INVALIDO  nao compilou.
Taxa de mortes = mortos / (mortos + sobreviventes); mutantes sem veredito e invalidos ficam fora da conta e sao contados a parte.

Operadores: ROR (< <= > >= == !=), LCR (&& ||), CONST (inteiros +1/-1), GUARD (condicao de `if` vira 0: remove a guarda), SHIFT (`x > y` vira `x > y + 1.0`
e `+ 1000.0`), RET (`cond ? 1 : 0` vira 0 ou 1). Os mutantes manuais M1-M9 do artigo/`c/resultado_kinducao.txt` estao em MANUAIS (`--manuais`); os que o gerador
tambem produz sao apontados (o M5, "so os 3 primeiros pares", nao tem operador generico e so existe como patch manual).

ESBMC: `--esbmc`, variavel ESBMC, caminho absoluto desta maquina ou PATH. Sem ESBMC o script PARA e diz isso (nao inventa resultado).
`check_phi4_duracao_fases` (phi8) fica de fora por padrao: seus harnesses levam ~30 min cada; use --com-phi4 (e um --timeout alto) para incluir.

Uso:  python mutacao.py [--workers 4] [--timeout 240] [--so-funcao check_perda_maxima] [--max-mutantes N] [--manuais] [--com-phi4 | --so-phi4] [--timeout-phi4 1800] [--so-ids G109,P004] [--rotulo _v19] [--saida resultados]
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
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
TIMEOUT_PHI4 = [1800]   # sobrescrito por --timeout-phi4
C = os.path.join(AQUI, "c")
ESBMC_ABS = ""

# funcao -> lista de (harness, unwind, nan_check), na ordem em que sao tentados (rapidos primeiro)
HARNESSES = {
    "nao_finito": [("harness_naofinito.c", 6, True)],
    "check_janela_na_fase": [("harness_naofinito.c", 6, True), ("harness_janela.c", 10, True)],
    "check_perda_maxima": [("harness_naofinito.c", 6, True), ("harness_perda.c", 10, True)],
    "check_falha_nao_reportada": [("harness_phi2.c", 5, True)],
    "check_phi5_duracao_ciclo": [("harness_naofinito.c", 6, True), ("harness_phi5.c", 10, True)],
    "check_phi6_sequencia_ativa": [("harness_phi6.c", 15, True)],
    "check_transicoes_validas": [("harness_transicoes.c", 14, True)],
    "check_phi4_duracao_fases": [("harness_naofinito.c", 6, True), ("harness_phi4_completude.c", 27, False), ("harness_phi4_soundness.c", 27, False)],   # completude (~150 s) antes da soundness (~1.800 s): mata mais cedo
}

# Mutantes manuais (resultado_kinducao.txt): id -> (funcao, trecho original, trecho mutado, resultado documentado no BMC)
MANUAIS = {
    "M1": ("check_perda_maxima", "if (v > limite) {", "if (v >= limite) {", "FAILED"),
    "M2": ("check_perda_maxima", "if (v > limite) {", "if (v > limite + 1.0) {", "FAILED"),
    "M3": ("check_janela_na_fase", "if (v >= maximo) {", "if (v > maximo) {", "FAILED"),
    "M4": ("check_transicoes_validas", "if (n > 0 && inicial >= 0 && states[0] != inicial) {", "if (0) {", "FAILED"),
    "M5": ("check_transicoes_validas", "    while (i < n) {\n        int a = states[i - 1];", "    while (i < n && i < 4) {\n        int a = states[i - 1];", "FAILED"),
    "M6": ("check_phi4_duracao_fases", "if (dur > limite) {", "if (dur > limite + 1000.0) {", "sem veredito em 600 s"),
    "M7": ("check_janela_na_fase", "if (nao_finito(v) || nao_finito(minimo) || nao_finito(maximo)) {", "if (0) {", "FAILED"),
    "M8": ("check_phi5_duracao_ciclo", "if (dur > t_ciclo_max) {", "if (dur >= t_ciclo_max) {", "FAILED"),
    "M9": ("check_falha_nao_reportada", "r.violado = (id_falha_ciclo == codigo_falha_proibido) ? 1 : 0;", "r.violado = 0;", "FAILED"),
}


def acha_esbmc(explicito=None):
    for c in (explicito, os.environ.get("ESBMC"), os.path.join(AQUI, "..", "..", "..", "..", "..", "ESBMC", "release", "bin", "esbmc.exe"), ESBMC_ABS, shutil.which("esbmc")):
        if c and os.path.isfile(c):
            return c
    return None


def funcoes(linhas):
    """{nome: (ini, fim)} em indices de linha (0-based, fim inclusivo) das funcoes de monitor_core.c."""
    out = {}
    i = 0
    while i < len(linhas):
        m = re.match(r"^(?:CheckResult|int)\s+(\w+)\s*\(", linhas[i])
        if m:
            j = i
            while not linhas[j].startswith("}"):
                j += 1
            out[m.group(1)] = (i, j)
            i = j
        i += 1
    return out


def codigo(linha):
    """(parte de codigo, comentario) -- tira comentarios /* */ de uma linha."""
    m = re.search(r"/\*.*?\*/", linha)
    cod = re.sub(r"/\*.*?\*/", lambda x: " " * len(x.group(0)), linha)
    return cod


ROR = {"<=": "<", ">=": ">", "<": "<=", ">": ">=", "==": "!=", "!=": "=="}
RE_ROR = re.compile(r"(?<![-<>=!])(<=|>=|==|!=|<|>)(?![=<>])")


def gera_mutantes(linhas, fn):
    ini, fim = fn
    for ln in range(ini + 1, fim):
        lin = linhas[ln]
        cod = codigo(lin)
        s = cod.strip()
        if not s or s.startswith(("*", "//", "#", "/*")) or s in ("{", "}"):
            continue
        # ROR
        for m in RE_ROR.finditer(cod):
            yield ln, "ROR", m.start(1), m.end(1), ROR[m.group(1)]
        # LCR
        for m in re.finditer(r"&&|\|\|", cod):
            yield ln, "LCR", m.start(), m.end(), "||" if m.group(0) == "&&" else "&&"
        # CONST +-1 (inteiros, nao parte de double nem de identificador)
        for m in re.finditer(r"(?<![\w.])(\d+)(?![\w.])", cod):
            v = int(m.group(1))
            for novo in (v + 1, v - 1):
                if novo >= 0:
                    yield ln, "CONST", m.start(1), m.end(1), str(novo)
        # GUARD: a condicao de um `if (...) {` (linha inteira) vira 0
        m = re.match(r"^(\s*)if \((.*)\) \{\s*$", cod)
        if m:
            yield ln, "GUARD", cod.index("(") + 1, cod.rindex(")"), "0"
        # SHIFT: `A > B` ou `A >= B` com B identificador -> B + 1.0 / B + 1000.0
        m = re.match(r"^\s*if \(.*?\s(?:>=|<=|>|<)\s+(\w+)\) \{\s*$", cod)
        if m:
            for k in ("1.0", "1000.0"):
                yield ln, "SHIFT" + k.split(".")[0], m.start(1), m.end(1), f"{m.group(1)} + {k}"
        # RET: `cond ? 1 : 0` -> 0 / 1
        m = re.search(r"=\s*(\(.*\)) \? 1 : 0;", cod)
        if m:
            yield ln, "RET0", m.start(1), m.end(0) - 1, "0"
            yield ln, "RET1", m.start(1), m.end(0) - 1, "1"


def aplica(linhas, ln, ini, fim, novo):
    out = list(linhas)
    out[ln] = out[ln][:ini] + novo + out[ln][fim:]
    return "".join(out)


def roda_esbmc(esbmc, harness, unwind, nan, pasta, timeout):
    cmd = [esbmc, harness, "monitor_core.c", "--unwind", str(unwind), "--overflow-check"] + (["--nan-check"] if nan else []) + ["--multi-property"]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=pasta, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "SEM_VEREDITO", time.time() - t0
    t = (r.stdout or "") + (r.stderr or "")
    if "VERIFICATION FAILED" in t:
        return "FAILED", time.time() - t0
    if "VERIFICATION SUCCESSFUL" in t:
        return "SUCCESSFUL", time.time() - t0
    if "ERROR" in t.upper() or "PARSING" in t.upper():
        return "INVALIDO", time.time() - t0
    return "SEM_VEREDITO", time.time() - t0


def avalia(esbmc, nome_func, texto, timeout, id_):
    timeout = TIMEOUT_PHI4[0] if nome_func == "check_phi4_duracao_fases" else timeout
    pasta = tempfile.mkdtemp(prefix="mut_")
    try:
        for f in os.listdir(C):
            if f.endswith((".h", ".c")) and f != "monitor_core.c":
                shutil.copy(os.path.join(C, f), pasta)
        with open(os.path.join(pasta, "monitor_core.c"), "w", encoding="utf-8", newline="") as f:
            f.write(texto)
        veredito, tempo, detalhe = "SOBREVIVENTE", 0.0, ""
        for harness, unwind, nan in HARNESSES[nome_func]:
            r, dt = roda_esbmc(esbmc, harness, unwind, nan, pasta, timeout)
            tempo += dt
            if r == "FAILED":
                return id_, "MORTO", tempo, harness
            if r == "INVALIDO":
                return id_, "INVALIDO", tempo, harness
            if r == "SEM_VEREDITO":
                veredito, detalhe = "SEM_VEREDITO", detalhe + harness + " "
        return id_, veredito, tempo, detalhe.strip()
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--esbmc", default=None)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=240, help="segundos por execucao do ESBMC")
    ap.add_argument("--so-funcao", default=None)
    ap.add_argument("--max-mutantes", type=int, default=None)
    ap.add_argument("--manuais", action="store_true", help="roda so os mutantes manuais M1-M9")
    ap.add_argument("--com-phi4", action="store_true")
    ap.add_argument("--timeout-phi4", type=int, default=1800, help="segundos por execucao do ESBMC nos harnesses de phi8 (soundness leva ~1.800 s sem mutacao)")
    ap.add_argument("--so-phi4", action="store_true", help="gera so os mutantes de phi8 (IDs P001...)")
    ap.add_argument("--so-ids", default=None, help="lista de IDs separados por virgula (ex.: G109,G110,P004): roda so esses")
    ap.add_argument("--rotulo", default="", help="sufixo dos arquivos de saida (ex.: _v19)")
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    TIMEOUT_PHI4[0] = args.timeout_phi4
    esbmc = acha_esbmc(args.esbmc)
    if not esbmc:
        sys.exit("ESBMC nao encontrado: defina a variavel ESBMC, passe --esbmc ou ponha esbmc no PATH. Nenhum resultado foi produzido.")
    with open(os.path.join(C, "monitor_core.c"), encoding="utf-8", newline="") as f:
        linhas = f.read().splitlines(keepends=True)
    fns = funcoes(linhas)
    tarefas = []   # (id, funcao, texto, descricao, operador)
    if args.manuais:
        base = "".join(linhas)
        for mid, (fun, velho, novo, doc) in MANUAIS.items():
            if base.count(velho) != 1 and not (base.count(velho) > 1 and mid in ("M1", "M2")):
                print(f"AVISO {mid}: trecho original aparece {base.count(velho)}x");
            ini, fim = fns[fun]
            corpo = "".join(linhas[ini:fim + 1])
            if corpo.count(velho) != 1:
                sys.exit(f"{mid}: trecho nao encontrado exatamente uma vez em {fun}")
            tarefas.append((mid, fun, base.replace(corpo, corpo.replace(velho, novo)), f"{velho.strip()}  ->  {novo.strip()}", "MANUAL"))
    else:
        n = 0
        n8 = 0
        for nome, rg in fns.items():
            e8 = nome == "check_phi4_duracao_fases"
            if nome not in HARNESSES or (args.so_funcao and nome != args.so_funcao) or (e8 and not (args.com_phi4 or args.so_phi4)) or (args.so_phi4 and not e8):
                continue
            for ln, op, a, b, novo in gera_mutantes(linhas, rg):
                texto = aplica(linhas, ln, a, b, novo)
                if texto == "".join(linhas):
                    continue
                if e8:
                    n8 += 1
                    mid = f"P{n8:03d}"
                else:
                    n += 1
                    mid = f"G{n:03d}"
                tarefas.append((mid, nome, texto, f"linha {ln + 1}: {linhas[ln].strip()[:90]}  [{op}: '{linhas[ln][a:b]}' -> '{novo}']", op))
        if args.max_mutantes:
            tarefas = tarefas[:: max(1, len(tarefas) // args.max_mutantes)][: args.max_mutantes]
        if args.so_ids:
            ids = {x.strip() for x in args.so_ids.split(",") if x.strip()}
            tarefas = [t for t in tarefas if t[0] in ids]
            faltam = ids - {t[0] for t in tarefas}
            if faltam:
                sys.exit("IDs nao gerados (confira --com-phi4/--so-phi4): " + ", ".join(sorted(faltam)))
    print(f"ESBMC: {esbmc}\n{len(tarefas)} mutantes; {args.workers} em paralelo; timeout {args.timeout} s por execucao")
    # controle: o nucleo ORIGINAL tem de passar em todos os harnesses usados, nas mesmas condicoes
    controle = {}
    base = "".join(linhas)
    usados = sorted({f for _, f, _, _, _ in tarefas})
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for fut in cf.as_completed([ex.submit(avalia, esbmc, f, base, args.timeout, f) for f in usados]):
            i, v, t, d = fut.result()
            controle[i] = (v, t)
    print("controle (nucleo original; esperado SOBREVIVENTE = todos os harnesses SUCCESSFUL):", {k: v[0] for k, v in controle.items()})
    res = {}
    desc = {t[0]: t for t in tarefas}
    with cf.ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(avalia, esbmc, f, txt, args.timeout, i) for i, f, txt, _, _ in tarefas]
        for k, fut in enumerate(cf.as_completed(futs), 1):
            i, v, t, d = fut.result()
            res[i] = (v, t, d)
            os.makedirs(os.path.join(args.saida, "mutacao"), exist_ok=True)
            with open(os.path.join(args.saida, "mutacao", "parcial" + args.rotulo + ".csv"), "a", encoding="utf-8", newline="") as fp:
                csv.writer(fp, delimiter=";").writerow([i, desc[i][1], v, f"{t:.1f}", d])
            if k % 10 == 0 or k == len(futs):
                print(f"  {k}/{len(futs)} concluidos", flush=True)
    por_fun = {}
    for i, (v, t, d) in res.items():
        por_fun.setdefault(desc[i][1], []).append((i, v))
    L = [f"# Mutação de `c/monitor_core.c` ({'mutantes manuais M1–M9' if args.manuais else 'mutantes gerados'})", "",
         f"ESBMC: `{esbmc}`; BMC com as opções da suíte (`--overflow-check`, `--nan-check` exceto φ8, `--multi-property`, `--unwind` como em `rodar_verificacao.sh`); timeout {args.timeout} s por execução.",
         "Controle (núcleo original, todos os harnesses da função): " + ", ".join(f"{k}: {'ok' if v[0] == 'SOBREVIVENTE' else v[0]}" for k, v in sorted(controle.items())), "",
         "| função | mutantes | mortos | sobreviventes | sem veredito | inválidos | taxa de mortes |", "|---|---|---|---|---|---|---|"]
    tot = {"MORTO": 0, "SOBREVIVENTE": 0, "SEM_VEREDITO": 0, "INVALIDO": 0}
    for fun, lst in sorted(por_fun.items()):
        c = {k: sum(1 for _, v in lst if v == k) for k in tot}
        for k in tot:
            tot[k] += c[k]
        taxa = f"{100*c['MORTO']/(c['MORTO']+c['SOBREVIVENTE']):.1f}%" if c["MORTO"] + c["SOBREVIVENTE"] else "—"
        L.append(f"| `{fun}` | {len(lst)} | {c['MORTO']} | {c['SOBREVIVENTE']} | {c['SEM_VEREDITO']} | {c['INVALIDO']} | {taxa} |")
    taxa = f"{100*tot['MORTO']/(tot['MORTO']+tot['SOBREVIVENTE']):.1f}%" if tot["MORTO"] + tot["SOBREVIVENTE"] else "—"
    L.append(f"| **total** | {len(res)} | {tot['MORTO']} | {tot['SOBREVIVENTE']} | {tot['SEM_VEREDITO']} | {tot['INVALIDO']} | **{taxa}** |")
    L += ["", "## Sobreviventes (inspeção manual: equivalente ou lacuna da prova?)", ""]
    for i in sorted(res):
        if res[i][0] == "SOBREVIVENTE":
            L.append(f"- `{i}` ({desc[i][1]}) {desc[i][3]}")
    L += ["", "## Sem veredito / inválidos", ""]
    for i in sorted(res):
        if res[i][0] in ("SEM_VEREDITO", "INVALIDO"):
            L.append(f"- `{i}` {res[i][0]} ({desc[i][1]}; {res[i][2]}) {desc[i][3]}")
    if args.manuais:
        L += ["", "## Manuais: resultado × documentado em `c/resultado_kinducao.txt`", "", "| mutante | função | BMC agora | documentado |", "|---|---|---|---|"]
        for mid, (fun, _o, _n, doc) in MANUAIS.items():
            if mid in res:
                L.append(f"| {mid} | {fun} | {res[mid][0]} | {doc} |")
    d = os.path.join(args.saida, "mutacao")
    os.makedirs(d, exist_ok=True)
    nome = ("mutacao_manuais" if args.manuais else "mutacao") + args.rotulo
    with open(os.path.join(d, nome + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(d, nome + ".csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["id", "funcao", "operador", "veredito", "tempo_s", "harness", "descricao"])
        for i in sorted(res):
            wr.writerow([i, desc[i][1], desc[i][4], res[i][0], f"{res[i][1]:.1f}", res[i][2], desc[i][3]])
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
