# -*- coding: utf-8 -*-
"""gera_scripts.py <n_sementes> [<duracao_s>] [<pasta_scripts>] -- gera os scripts do harness de conformidade (um por semente).
Cada script: estado 'maquina saudavel' (cenarios/00_inicializa.txt do pacote), operador logado, AUTOMATICO, ABS em bypass, receita A0 ALEATORIA
(habilitacao, tempos curtos e faixas por semente) e `randrun` (estimulos aleatorios adaptativos; ver rand_driver.inc)."""
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
PERFIL = sys.argv[4] if len(sys.argv) > 4 else 'caos'      # 'caos' | 'cobertura'
QUIET = 1 if PERFIL == 'cobertura' else 0
PREFIXO = 'cob' if QUIET else 'conf'
DUR = int(float(sys.argv[2]) * 1000) if len(sys.argv) > 2 else 1_800_000
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(AQUI, "scripts")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith(".txt") and f.startswith(PREFIXO + "_"):
        os.remove(os.path.join(OUT, f))

# passo: (prob. habilitado, faixa de TEMPO em s, MINIMO, MAXIMO)
PASSOS = {
    "020": (0.85, (1, 4), (4, 4), (8, 8)),
    "030": (0.85, (1, 4), (5.5, 5.5), (7, 7)),
    "050": (0.85, (1, 5), (0, 0), (10, 10)),
    "060": (0.85, (1, 4), (0, 0), (10, 10)),
    "070": (0.55, (1, 4), (0, 0), (10, 10)),
    "080": (0.55, (2, 6), (1, 1), (5, 5)),
    "085": (0.55, (1, 4), (0, 0), (0, 0)),
    "090": (0.55, (1, 4), (0, 0), (3, 3)),
    "100": (0.55, (1, 3), (0, 0), (0, 0)),
}
for sem in range(1, N + 1):
    r = random.Random(8000 + sem)
    L = ["include cenarios/00_inicializa.txt", 'set "DV_PC_PLC".DATA.OPERADOR 1', "set PC35S10 1",
         "set PC29S06 %d" % (0 if r.random() < (0.03 if QUIET else 0.12) else 1), "force ABS_OFF 1", 'set "DV_PC_PLC".DATA.A0_RECEITA 1']
    for p, (ph, (t0, t1), (m0, _), (x0, _)) in PASSOS.items():
        hab = 1 if r.random() < (0.93 if QUIET else ph) else 0
        L.append('set "DV_PC_PLC".DATA.A0_RECEITA_PASSO_%s.HABILITADO %d' % (p, hab))
        L.append('set "DV_PC_PLC".DATA.A0_RECEITA_PASSO_%s.TEMPO %d' % (p, r.randint(t0, t1) * (1000 if p == "100" else 1)))
        L.append('set "DV_PC_PLC".DATA.A0_RECEITA_PASSO_%s.MINIMO %g' % (p, m0))
        L.append('set "DV_PC_PLC".DATA.A0_RECEITA_PASSO_%s.MAXIMO %g' % (p, x0))
    L += ["run 1500", "randrun %d %d 1 %d" % (sem, DUR, QUIET)]
    with open(os.path.join(OUT, "%s_%03d.txt" % (PREFIXO, sem)), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
print("scripts:", N, "em", OUT)
