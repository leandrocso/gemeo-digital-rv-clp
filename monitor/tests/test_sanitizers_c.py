# -*- coding: utf-8 -*-
"""
test_sanitizers_c.py -- item 9a: o NUCLEO EM C (c/monitor_core.c) sob AddressSanitizer + UBSan, comparado com monitor_core.py.

O que faz:
  1. compila tests/sanitizers_driver.c (que inclui c/monitor_core.c) com clang -fsanitize=address,undefined -fno-sanitize-recover
     (no Windows, dentro do ambiente do Visual Studio Build Tools: vcvars64.bat; o clang vem do LLVM);
  2. gera casos aleatorios (semente fixa) para as 8 funcoes: tracos de ate N_MAX=14 registros, grafos de ate 35 arestas,
     valores finitos, NaN, +-inf, DBL_MAX, -0.0 e o sentinela -1.0; vetores sao alocados com tamanho EXATO no driver;
  3. roda o executavel (qualquer achado de ASan/UBSan aborta) e compara cada resposta com a de monitor_core.py.

Uso:  python tests/test_sanitizers_c.py [--casos 4000] [--semente 1] [--controle]
  --controle : compila uma copia do nucleo com um defeito plantado (i <= n em check_janela_na_fase) e exige que o ASan o acuse;
               serve para provar que o aparato enxerga erro de memoria.
Escopo (honesto): estados em [0, NUM_PHASES) (ou [0, 22) para passos do CLP), como nas faixas dos harnesses do ESBMC; check_phi6_sequencia_ativa
e testada tambem com inteiros quaisquer (como o harness_phi6.c). Estado fora da faixa nas demais funcoes NAO e testado (fora do contrato).
"""
from __future__ import annotations

import argparse
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
import monitor_core as py  # noqa: E402

N_MAX = 14
ARESTAS_MAX = 35
NUM_FASES = 13
NUM_PASSOS = 22
DBL_MAX = 1.7976931348623157e308
VCVARS = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
LLVM_BIN = r"C:\Program Files\LLVM\bin"
LLVM_RT = r"C:\Program Files\LLVM\lib\clang"


def _rt_dirs():
    out = []
    if os.path.isdir(LLVM_RT):
        for v in os.listdir(LLVM_RT):
            d = os.path.join(LLVM_RT, v, "lib", "windows")
            if os.path.isdir(d):
                out.append(d)
    return out


def compilar(fonte_driver, exe, incluir):
    flags = ["-g", "-O1", "-fsanitize=address,undefined,float-divide-by-zero", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
             "-I", incluir, fonte_driver, "-o", exe]
    if os.name == "nt":
        if not os.path.isfile(VCVARS):
            sys.exit("vcvars64.bat nao encontrado (instale o Visual Studio Build Tools com o componente de C++)")
        bat = exe + ".build.bat"  # .bat temporario: evita problemas de aspas do cmd /c
        with open(bat, "w", encoding="utf-8") as fh:
            fh.write(f'@echo off\ncall "{VCVARS}" >nul 2>nul\nset "PATH=%PATH%;{LLVM_BIN}"\n'
                     "clang -D_CRT_SECURE_NO_WARNINGS " + " ".join(f'"{x}"' for x in flags) + "\n")
        r = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True)
    else:
        r = subprocess.run([shutil.which("clang") or shutil.which("gcc") or "cc"] + flags + ["-lm"], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.isfile(exe):
        sys.exit("falha ao compilar:\n" + r.stdout + r.stderr)


def executar(exe, entrada):
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(_rt_dirs() + [env.get("PATH", "")])
    env["ASAN_OPTIONS"] = "abort_on_error=0:halt_on_error=1:detect_leaks=0"
    env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"
    return subprocess.run([exe], input=entrada, capture_output=True, text=True, env=env)


# ---------------------------------------------------------------- geracao
def d(x):
    if isinstance(x, float) and math.isnan(x):
        return "nan"
    if x == math.inf:
        return "inf"
    if x == -math.inf:
        return "-inf"
    return float(x).hex()


def val(r, ref=None):
    k = r.random()
    if k < 0.04:
        return math.nan
    if k < 0.07:
        return r.choice([math.inf, -math.inf])
    if k < 0.10:
        return r.choice([DBL_MAX, -DBL_MAX, -0.0, 0.0, 5e-324])
    if ref is not None and k < 0.4:
        return ref + r.choice([-1e-9, 0.0, 1e-9, 0.5, -0.5])
    return round(r.uniform(-5.0, 250.0), 3)


def ts(r):
    k = r.random()
    if k < 0.12:
        return -1.0  # TIMESTAMP_INEXISTENTE
    if k < 0.15:
        return r.choice([math.nan, math.inf])
    return round(r.uniform(0.0, 400.0), 3)


def tracos(r, hi):
    n = r.randint(0, N_MAX)
    return n, [r.randrange(hi) for _ in range(n)]


def caso_J(r):
    n, s = tracos(r, NUM_FASES)
    idx = r.randrange(NUM_FASES)
    s = [idx if r.random() < 0.5 else x for x in s]
    v = [val(r) for _ in s]
    lo = round(r.uniform(0, 5), 2)
    hi = lo + round(r.uniform(0, 8), 2)
    if r.random() < 0.15:
        v = [r.choice([lo, hi, lo - 1e-9, hi - 1e-9, hi + 1e-9]) for _ in s]
    if r.random() < 0.05:
        lo, hi = r.choice([(math.nan, 5.0), (0.0, math.inf), (hi, lo)])
    return ("J", [n, *s, *map(d, v), idx, d(lo), d(hi)]), ("J", (n, s, v, idx, lo, hi))


def caso_P(r):
    n, s = tracos(r, NUM_FASES)
    idx = r.randrange(NUM_FASES)
    s = [idx if r.random() < 0.5 else x for x in s]
    lim = round(r.uniform(0, 3), 2)
    v = [r.choice([lim, lim + 1e-9, lim - 1e-9, val(r)]) for _ in s]
    if r.random() < 0.05:
        lim = r.choice([math.nan, math.inf, -1.0])
    return ("P", [n, *s, *map(d, v), idx, d(lim)]), ("P", (n, s, v, idx, lim))


def caso_F(r):
    a, b = r.randrange(-3, 130), r.randrange(-3, 130)
    if r.random() < 0.3:
        b = a
    return ("F", [a, b]), ("F", (a, b))


def caso_Q(r):
    num = r.choice([NUM_FASES, NUM_PASSOS])
    n, s = tracos(r, num)
    ti = [ts(r) for _ in s]
    to = [t + r.uniform(0, 30) if t >= 0 and r.random() < 0.8 else ts(r) for t in ti]
    tm = [val(r) if r.random() < 0.1 else round(r.uniform(1, 60), 2) for _ in range(num)]
    return ("Q", [n, *s, *map(d, ti), *map(d, to), num, *map(d, tm)]), ("Q", (n, s, ti, to, tm, num))


def grafo(r, nos):
    ne = r.randint(0, ARESTAS_MAX)
    ef = [r.randrange(nos) for _ in range(ne)]
    et = [r.randrange(nos) for _ in range(ne)]
    return ne, ef, et


def caso_T(r):
    ne, ef, et = grafo(r, NUM_PASSOS)
    n = r.randint(0, N_MAX)
    inicial = r.choice([-1] + [r.randrange(NUM_PASSOS)])
    s = []
    if n:
        atual = inicial if inicial >= 0 else r.randrange(NUM_PASSOS)
        s.append(atual)
        while len(s) < n:
            sucs = [b for a, b in zip(ef, et) if a == s[-1]]
            s.append(r.choice(sucs) if sucs and r.random() < 0.85 else r.randrange(NUM_PASSOS))
        if r.random() < 0.15:
            s[0] = r.randrange(NUM_PASSOS)
    return ("T", [n, *s, ne, *ef, *et, inicial]), ("T", (n, s, ef, et, ne, inicial))


def caso_C(r):
    n, s = tracos(r, NUM_FASES)
    if n and r.random() < 0.6:
        s[r.randrange(n)] = 2
        s[r.randrange(n)] = 12
    ti = [ts(r) for _ in s]
    to = [t + r.uniform(0, 300) if t >= 0 and r.random() < 0.8 else ts(r) for t in ti]
    ini, fim = (2, 12) if r.random() < 0.8 else (r.randrange(NUM_FASES), r.randrange(NUM_FASES))
    tmax = r.choice([288.2, 100.0, 0.0, math.nan, math.inf, round(r.uniform(1, 400), 2)])
    return ("C", [n, *s, *map(d, ti), *map(d, to), ini, fim, d(tmax)]), ("C", (n, s, ti, to, ini, fim, tmax))


def caso_S(r):
    na = r.randint(0, N_MAX)
    seq = [r.randrange(NUM_FASES) for _ in range(na)]
    k = r.random()
    if k < 0.35:
        s = list(seq)
    elif k < 0.55:
        s = seq[:r.randint(0, na)]
    elif k < 0.7:
        s = seq + [r.randrange(NUM_FASES) for _ in range(r.randint(0, N_MAX - na))] if na < N_MAX else list(seq)
    else:
        s = [r.choice([r.randrange(NUM_FASES), r.randint(-2**31, 2**31 - 1), 0, -1, 2**31 - 1, -2**31]) for _ in range(r.randint(0, N_MAX))]
    if s and r.random() < 0.2:
        s[r.randrange(len(s))] = r.randrange(NUM_FASES)
    s = s[:N_MAX]
    return ("S", [len(s), *s, na, *seq]), ("S", (len(s), s, seq, na))


def caso_N(r):
    x = val(r)
    return ("N", [d(x)]), ("N", (x,))


GERADORES = {"J": caso_J, "P": caso_P, "F": caso_F, "Q": caso_Q, "T": caso_T, "C": caso_C, "S": caso_S, "N": caso_N}
ROTULO = {"J": "check_janela_na_fase", "P": "check_perda_maxima", "F": "check_falha_nao_reportada", "Q": "check_phi4_duracao_fases",
          "T": "check_transicoes_validas", "C": "check_phi5_duracao_ciclo", "S": "check_phi6_sequencia_ativa", "N": "nao_finito"}


def py_resultado(op, a):
    f = {"J": py.check_janela_na_fase, "P": py.check_perda_maxima, "F": py.check_falha_nao_reportada, "Q": py.check_phi4_duracao_fases,
         "T": py.check_transicoes_validas, "C": py.check_phi5_duracao_ciclo, "S": py.check_phi6_sequencia_ativa}.get(op)
    if op == "N":
        return ("N", int(py.nao_finito(a[0])))
    return f(*a)


def num(tok):
    t = tok.lower()
    if "nan" in t:
        return math.nan
    if "inf" in t:
        return -math.inf if t.startswith("-") else math.inf
    return float.fromhex(tok)


def igual(x, y):
    if isinstance(x, float) and isinstance(y, float):
        return (math.isnan(x) and math.isnan(y)) or x == y
    return x == y


def parse_saida(op, linha):
    p = linha.split()
    if op == "N":
        return ("N", int(p[1]))
    return (int(p[0]), int(p[1]), num(p[2]), num(p[3]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=4000, help="casos por funcao")
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--controle", action="store_true", help="controle negativo: defeito plantado tem de ser acusado pelo ASan")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="san_")
    drv = os.path.join(AQUI, "sanitizers_driver.c")
    ext = ".exe" if os.name == "nt" else ""
    try:
        if a.controle:
            src = open(os.path.join(RAIZ, "c", "monitor_core.c"), encoding="utf-8", errors="replace").read()
            assert "while (i < n) {" in src
            bug = src.replace("while (i < n) {", "while (i <= n) {", 1)  # leitura states[n]/valor[n] fora do vetor
            os.makedirs(os.path.join(tmp, "c"))
            open(os.path.join(tmp, "c", "monitor_core.c"), "w", encoding="utf-8").write(bug)
            shutil.copy(os.path.join(RAIZ, "c", "monitor_core.h"), os.path.join(tmp, "c", "monitor_core.h"))
            drv2 = os.path.join(tmp, "sanitizers_driver.c")
            shutil.copy(drv, drv2)
            exe = os.path.join(tmp, "ctrl" + ext)
            compilar(drv2, exe, os.path.join(tmp, "c"))
            r = random.Random(a.semente)
            ent = "\n".join(" ".join(map(str, [op] + args)) for op, args in (caso_J(r)[0] for _ in range(300))) + "\n"
            p = executar(exe, ent)
            achou = p.returncode != 0 and ("AddressSanitizer" in p.stderr or "runtime error" in p.stderr)
            print("CONTROLE NEGATIVO:", "OK - sanitizer acusou o defeito plantado" if achou else "FALHOU - o defeito plantado NAO foi acusado",
                  "| rc =", p.returncode)
            print((p.stderr or "").splitlines()[1][:160] if achou and len(p.stderr.splitlines()) > 1 else "")
            sys.exit(0 if achou else 1)

        exe = os.path.join(tmp, "san" + ext)
        compilar(drv, exe, os.path.join(RAIZ, "c"))
        print("compilado com ASan+UBSan:", exe)
        r = random.Random(a.semente)
        total = diverge = 0
        resumo = {}
        for op, gerar in GERADORES.items():
            casos = [gerar(r) for _ in range(a.casos)]
            ent = "\n".join(" ".join(map(str, [op2] + args)) for (op2, args), _ in casos) + "\n"
            p = executar(exe, ent)
            if p.returncode != 0:
                print(f"[{ROTULO[op]}] SANITIZER/ERRO rc={p.returncode}\n" + p.stderr[:3000])
                sys.exit(1)
            linhas = p.stdout.splitlines()
            assert len(linhas) == len(casos), (op, len(linhas), len(casos))
            div, dist = 0, {}
            for (_, (op3, py_args)), lin in zip(casos, linhas):
                c = parse_saida(op, lin)
                e = py_resultado(op, py_args)
                if not all(igual(x, y) for x, y in zip(c, e)):
                    div += 1
                    if div <= 3:
                        print(f"  DIVERGE {ROTULO[op]} args={py_args}\n    C={c}\n    PY={e}")
                if op != "N":
                    chave = (c[0], c[1] if c[1] < 0 else "i>=0")
                    dist[chave] = dist.get(chave, 0) + 1
            total += len(casos)
            diverge += div
            resumo[op] = (len(casos), div, dist)
        print("\nfuncao                         casos  diverg.  (violado, indice) -> contagem")
        for op, (n, dv, dist) in resumo.items():
            print(f"{ROTULO[op]:28s} {n:7d} {dv:8d}  {dict(sorted(dist.items(), key=str))}")
        print(f"\nTOTAL {total} casos; divergencias C x Python: {diverge}; achados de ASan/UBSan: 0 (qualquer achado aborta o executavel)")
        sys.exit(1 if diverge else 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
