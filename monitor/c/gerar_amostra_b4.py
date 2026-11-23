# -*- coding: utf-8 -*-
"""Gera c/amostra_b4.h: casos concretos com o veredito B4 ESPERADO calculado pelo Python (veredito.py), para o
harness_b4_diferencial.c conferir que o C (veredito_b4.c) devolve exatamente o mesmo.

    python c/gerar_amostra_b4.py            # grava c/amostra_b4.h
    python c/gerar_amostra_b4.py --confere  # sai com erro se o arquivo gravado estiver desatualizado

Casos: (1) os combinadores b4_safety / b4_guarded / b4_resposta em TODAS as combinacoes de entrada;
(2) casos de TRACO por condicao (janela, perda, phi7, phi8, phi9, phi10), semente fixa, incluindo estado fora da faixa,
passo que nao saiu (t_out = -1), passo aberto, valores nas fronteiras e `anterior` definitivo.
"""
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import veredito as V                    # noqa: E402

SAIDA = os.path.join(AQUI, "amostra_b4.h")
SEMENTE = 20261111
MAXN, MAXE, MAXEST = 6, 8, 8
POR_KIND = 40
N_PHI8 = 6           # phi8 tem muitas contas em double: com 15 e com 40 casos o ESBMC passou de 900 s (regra 7)
INEXISTENTE = -1.0
SEM_PRAZO = 1.0e9


def d(x):
    return repr(float(x))


def arr(v, n, fmt):
    v = list(v) + [0] * (n - len(v))
    return "{" + ", ".join(fmt(x) for x in v) + "}"


def combinadores():
    linhas = []
    for violado in (0, 1):
        for done in (0, 1):
            for ant in range(4):
                linhas.append((0, violado, 0, done, ant, int(V.b4_safety(violado, done, ant))))
    for violado in (0, 1):
        for flag in (0, 1):
            for done in (0, 1):
                for ant in range(4):
                    linhas.append((1, violado, flag, done, ant, int(V.b4_guarded(violado, flag, done, ant))))
                    linhas.append((2, violado, flag, done, ant, int(V.b4_resposta(violado, flag, done, ant))))
    return linhas


def casos_traco(rng):
    casos = []

    def base(kind):
        return dict(kind=kind, n=0, states=[], t_in=[], t_out=[], valor=[], idx=0, fim=0, a=0.0, b=0.0, aberto=0, done=0,
                    anterior=2, ne=0, ef=[], et=[], inicial=-1, tmax=[0.0] * MAXEST, num_estados=1, esperado=0)

    def ant():
        return rng.choice([2, 2, 2, 1, 0, 3])

    base_seed = rng.getrandbits(32)
    rng = random.Random(base_seed + 12)
    for _ in range(POR_KIND):                                   # 1 janela / 2 perda
        for kind in (1, 2):
            c = base(kind)
            n = rng.randint(0, 5)
            c["n"] = n
            c["states"] = [rng.randint(0, 8) for _ in range(n)]
            c["idx"] = rng.randint(0, 8)
            mn = rng.choice([0.0, 0.5, 1.0, 5.0])
            mx = mn + rng.choice([0.0, 1.0, 5.0, 200.0])
            c["a"], c["b"] = (mn, mx) if kind == 1 else (mx, 0.0)
            ref = mx if kind == 2 else rng.choice([mn, mx])
            c["valor"] = [rng.choice([mn - 1.0, mn, (mn + mx) / 2, mx, mx + 0.5, 0.0, ref]) for _ in range(n)]
            c["done"], c["anterior"] = rng.randint(0, 1), ant()
            casos.append(c)
    rng = random.Random(base_seed + 3)
    for _ in range(POR_KIND):                                   # 3 phi7
        c = base(3)
        c["idx"], c["fim"] = rng.choice([(30, 30), (70, 30), (30, 70), (0, 30), (102, 102)]), 0
        c["idx"], c["fim"] = c["idx"][0], c["idx"][1]
        c["done"], c["anterior"] = rng.randint(0, 1), ant()
        casos.append(c)
    rng = random.Random(base_seed + 4)
    for k in range(N_PHI8):                                     # 4 phi8
        c = base(4)
        bom = k % 3 != 0                                        # 2/3 dos casos: traco BEM COMPORTADO (exercita VIOL_PRES / OK_PRES)
        nest = 8 if bom else rng.choice([6, 8])
        n = rng.randint(1, 4) if bom else rng.randint(0, 5)
        c["n"], c["num_estados"] = n, nest
        if bom:
            c["states"] = [rng.randint(0, nest - 1) for _ in range(n)]
            c["tmax"] = [rng.choice([30.0, 60.0, 60.0, SEM_PRAZO]) for _ in range(MAXEST)]
        else:
            c["states"] = [rng.choice([rng.randint(0, nest - 1)] * 6 + [nest, -1]) for _ in range(n)]
            c["tmax"] = [rng.choice([5.0, 10.0, 30.0, 60.0, SEM_PRAZO]) for _ in range(MAXEST)]
        t, tin, tout = 0.0, [], []
        for _i in range(n):
            tin.append(t)
            dur = rng.choice([1.0, 5.0, 12.0, 20.0]) if bom else rng.choice([1.0, 5.0, 12.0, 40.0, 100.0])
            tout.append(INEXISTENTE if (not bom and rng.random() < 0.15) else t + dur)
            t += dur
        c["t_in"], c["t_out"] = tin, tout
        c["aberto"], c["done"], c["anterior"] = rng.randint(0, 1), (rng.randint(0, 1) if not bom else int(k % 5 == 0)), ant()
        casos.append(c)
    rng = random.Random(base_seed + 5)
    for _ in range(POR_KIND):                                   # 5 phi9
        c = base(5)
        n = rng.randint(0, 5)
        c["n"], c["idx"], c["fim"] = n, 2, 5
        c["states"] = [rng.choice([2, 3, 4, 5, 6, 1, 0]) for _ in range(n)]
        t, tin, tout = rng.choice([0.0, 3.0]), [], []
        for _i in range(n):
            tin.append(t)
            dur = rng.choice([1.0, 8.0, 20.0, 60.0])
            tout.append(INEXISTENTE if rng.random() < 0.2 else t + dur)
            t += dur
        c["t_in"], c["t_out"] = tin, tout
        c["a"] = rng.choice([10.0, 30.0, 60.0, 120.0])
        c["done"], c["anterior"] = rng.randint(0, 1), ant()
        casos.append(c)
    rng = random.Random(base_seed + 6)
    for k in range(POR_KIND):                                   # 6 phi10
        c = base(6)
        n = rng.randint(0, 5)
        ne = rng.randint(2, MAXE)
        c["n"], c["ne"] = n, ne
        c["ef"] = [rng.randint(0, 6) for _ in range(ne)]
        c["et"] = [rng.randint(0, 6) for _ in range(ne)]
        if k % 2 == 0 and n:                                    # metade: caminho VALIDO pelo grafo (exercita OK_PRES / OK_DEF)
            s = [c["ef"][0]]
            while len(s) < n:
                nxt = [c["et"][j] for j in range(ne) if c["ef"][j] == s[-1]]
                s.append(rng.choice(nxt) if nxt else rng.randint(0, 6))
            c["states"] = s
            c["inicial"] = rng.choice([-1, s[0]])
        else:                                                   # outra metade: aleatorio, alguns pares casam arestas
            c["states"] = [rng.randint(0, 6) for _ in range(n)]
            for i in range(1, n):
                if rng.random() < 0.5:
                    j = rng.randrange(ne)
                    c["states"][i - 1], c["states"][i] = c["ef"][j], c["et"][j]
            c["inicial"] = rng.choice([-1, -1, 0, c["states"][0] if n else 0])
        c["done"], c["anterior"] = rng.randint(0, 1), ant()
        casos.append(c)

    # casos ESPECIAIS: garantem os ramos raros (VIOL_PRES de phi8/phi9/phi10; passo aberto sem prazo; fim no prazo)
    e = base(4); e.update(n=2, num_estados=8, states=[1, 2], t_in=[0.0, 5.0], t_out=[5.0, 7.0], tmax=[30.0] * MAXEST,
                          aberto=1, done=0, anterior=2)
    casos.append(e)                                                              # phi8: passo aberto dentro do prazo -> VIOL_PRES
    e = base(4); e.update(n=2, num_estados=8, states=[1, 2], t_in=[0.0, 5.0], t_out=[5.0, 7.0], tmax=[SEM_PRAZO] * MAXEST,
                          aberto=1, done=0, anterior=2)
    casos.append(e)                                                              # phi8: passo aberto SEM prazo -> OK_PRES
    e = base(5); e.update(n=2, idx=2, fim=5, states=[2, 3], t_in=[0.0, 10.0], t_out=[10.0, INEXISTENTE], a=30.0, done=0, anterior=2)
    casos.append(e)                                                              # phi9: ciclo sem fim dentro do prazo -> VIOL_PRES
    e = base(5); e.update(n=3, idx=2, fim=5, states=[2, 3, 5], t_in=[0.0, 10.0, 20.0], t_out=[10.0, 20.0, 25.0], a=30.0, done=0, anterior=2)
    casos.append(e)                                                              # phi9: fim no prazo -> OK_DEF
    e = base(6); e.update(n=1, states=[0], ne=1, ef=[0], et=[1], inicial=-1, done=0, anterior=1)
    casos.append(e)                                                              # phi10: so 1 registro, guarda falsa -> mantem VIOL_PRES
    e = base(6); e.update(n=2, states=[0, 1], ne=1, ef=[0], et=[1], inicial=0, done=0, anterior=2)
    casos.append(e)                                                              # phi10: caminho valido em andamento -> OK_PRES
    e = base(1); e.update(n=0, idx=2, a=0.0, b=5.0, done=0, anterior=1)
    casos.append(e)                                                              # janela: fase ausente, guarda falsa -> mantem VIOL_PRES
    e = base(2); e.update(n=0, idx=3, a=0.5, done=0, anterior=1)
    casos.append(e)                                                              # perda: fase ausente, guarda falsa -> mantem VIOL_PRES

    for c in casos:                                             # veredito esperado = o do Python
        k = c["kind"]
        n, st, ti, to = c["n"], c["states"], c["t_in"], c["t_out"]
        if k == 1:
            v = V.b4_janela(n, st, c["valor"], c["idx"], c["a"], c["b"], c["done"], c["anterior"])
        elif k == 2:
            v = V.b4_perda(n, st, c["valor"], c["idx"], c["a"], c["done"], c["anterior"])
        elif k == 3:
            v = V.b4_phi7(c["idx"], c["fim"], c["done"], c["anterior"])
        elif k == 4:
            v = V.b4_phi8(n, st, ti, to, c["tmax"], c["num_estados"], c["aberto"], c["done"], c["anterior"])
        elif k == 5:
            v = V.b4_phi9(n, st, ti, to, c["idx"], c["fim"], c["a"], c["done"], c["anterior"])
        else:
            v = V.b4_phi10(n, st, c["ef"], c["et"], c["ne"], c["inicial"], c["done"], c["anterior"])
        c["esperado"] = int(v)
    return casos


def gera():
    rng = random.Random(SEMENTE)
    comb = combinadores()
    casos = sorted(casos_traco(rng), key=lambda c: c["kind"])      # agrupados por condicao: o harness percorre so a faixa de cada uma
    faixas = {k: (min(i for i, c in enumerate(casos) if c["kind"] == k), 1 + max(i for i, c in enumerate(casos) if c["kind"] == k)) for k in range(1, 7)}
    L = ["/* GERADO por c/gerar_amostra_b4.py (Python = veredito.py) -- NAO editar a mao. Semente %d. */" % SEMENTE,
         "#ifndef AMOSTRA_B4_H", "#define AMOSTRA_B4_H", "",
         "#define B4_N_COMB %d" % len(comb),
         "/* {tipo (0 safety, 1 guarded, 2 resposta), violado, flag, done, anterior, esperado} */",
         "static const int B4_COMB[B4_N_COMB][6] = {"]
    L += ["    {%s}," % ", ".join(str(x) for x in c) for c in comb]
    L += ["};", "", "#define B4_MAXN %d" % MAXN, "#define B4_MAXE %d" % MAXE, "#define B4_MAXEST %d" % MAXEST,
          "#define B4_N_TRACO %d" % len(casos)] + ["#define B4_INI_%d %d\n#define B4_FIM_%d %d" % (k, a, k, b)
                                                    for k, (a, b) in faixas.items()] + [""] + [
          "/* kind: 1 janela, 2 perda, 3 phi7, 4 phi8, 5 phi9, 6 phi10. idx/fim/a/b: parametros da condicao "
          "(janela: idx=fase, a=min, b=max; perda: a=limite; phi7: idx=id_falha, fim=proibido; phi9: idx=inicio, fim=fim, a=t_ciclo_max). */",
          "typedef struct {",
          "    int kind; int n; int states[B4_MAXN]; double t_in[B4_MAXN]; double t_out[B4_MAXN]; double valor[B4_MAXN];",
          "    int idx; int fim; double a; double b; int aberto; int done; int anterior;",
          "    int ne; int ef[B4_MAXE]; int et[B4_MAXE]; int inicial; double tmax[B4_MAXEST]; int num_estados; int esperado;",
          "} CasoB4;", "", "static const CasoB4 B4_TRACOS[B4_N_TRACO] = {"]
    for c in casos:
        L.append("    {%d, %d, %s, %s, %s, %s, %d, %d, %s, %s, %d, %d, %d, %d, %s, %s, %d, %s, %d, %d}," % (
            c["kind"], c["n"], arr(c["states"], MAXN, str), arr(c["t_in"], MAXN, d), arr(c["t_out"], MAXN, d),
            arr(c["valor"], MAXN, d), c["idx"], c["fim"], d(c["a"]), d(c["b"]), c["aberto"], c["done"], c["anterior"],
            c["ne"], arr(c["ef"], MAXE, str), arr(c["et"], MAXE, str), c["inicial"], arr(c["tmax"], MAXEST, d),
            c["num_estados"], c["esperado"]))
    L += ["};", "", "#endif /* AMOSTRA_B4_H */", ""]
    return "\n".join(L)


if __name__ == "__main__":
    txt = gera()
    if "--confere" in sys.argv:
        atual = ""
        if os.path.isfile(SAIDA):
            with open(SAIDA, encoding="utf-8") as f:
                atual = f.read()
        sys.exit(0 if atual == txt else "c/amostra_b4.h desatualizado: python c/gerar_amostra_b4.py")
    with open(SAIDA, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("gravado:", SAIDA)
