"""
testa_naofinito.py -- NaN e +-infinito sao VIOLACAO no nucleo (monitor_core.py) e no monitor
completo. Espelha, em Python, o que harness_naofinito.c prova no ESBMC para o nucleo em C.

Uso:  python testa_naofinito.py     (sai com codigo 1 se algum caso falhar)
"""
from __future__ import annotations

import sys

import monitor_core as core
from automaton import Phase
from config import load_circuit_config
from monitor import run_monitor
from scenarios import cenario_nominal

NAN, INF = float("nan"), float("inf")
falhas = []


def confere(nome, cond):
    print(("OK    " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)


for rotulo, v in (("NaN", NAN), ("+inf", INF), ("-inf", -INF)):
    confere(f"janela: valor {rotulo} viola", core.check_janela_na_fase(1, [0], [v], 0, 1.0, 5.0)[0] == 1)
    confere(f"perda: valor {rotulo} viola", core.check_perda_maxima(1, [0], [v], 0, 0.5)[0] == 1)
    confere(f"phi4: t_in {rotulo} viola", core.check_phi4_duracao_fases(1, [0], [v], [3.0], [5.0], 1)[0] == 1)
    confere(f"phi4: t_out {rotulo} viola", core.check_phi4_duracao_fases(1, [0], [0.0], [v], [5.0], 1)[0] == 1)
    confere(f"phi5: inicio {rotulo} viola",
            core.check_phi5_duracao_ciclo(2, [2, 12], [v, 50.0], [-1.0, -1.0], 2, 12, 100.0)[0] == 1)
    confere(f"phi5: fim {rotulo} viola",
            core.check_phi5_duracao_ciclo(2, [2, 12], [0.0, v], [-1.0, -1.0], 2, 12, 100.0)[0] == 1)
    confere(f"phi5: fim ausente, ultimo t_out {rotulo} viola",
            core.check_phi5_duracao_ciclo(1, [2], [0.0], [v], 2, 12, 100.0)[0] == 1)

# limites nao finitos tambem reprovam (nao ha como avaliar contra eles)
confere("janela: limite NaN viola", core.check_janela_na_fase(1, [0], [2.0], 0, NAN, 5.0)[0] == 1)
confere("perda: limite NaN viola", core.check_perda_maxima(1, [0], [0.1], 0, NAN)[0] == 1)

# o comportamento FINITO nao mudou
confere("janela: valor dentro nao viola", core.check_janela_na_fase(1, [0], [2.0], 0, 1.0, 5.0) == (0, 0, 2.0, 5.0))
confere("janela: v == MAX viola (fronteira aberta)", core.check_janela_na_fase(1, [0], [5.0], 0, 1.0, 5.0)[0] == 1)
confere("perda: v == limite nao viola (fronteira fechada)", core.check_perda_maxima(1, [0], [0.5], 0, 0.5)[0] == 0)
confere("phi4: sentinela -1.0 segue o caso (b)",
        core.check_phi4_duracao_fases(1, [0], [0.0], [-1.0], [5.0], 1) == (1, 0, -1.0, 5.0))
confere("phi4: duracao dentro do prazo nao viola", core.check_phi4_duracao_fases(1, [0], [0.0], [3.0], [5.0], 1)[0] == 0)
confere("nao_finito: finitos", not core.nao_finito(0.0) and not core.nao_finito(-1e308) and not core.nao_finito(1e308))
confere("nao_finito: NaN e infinitos", core.nao_finito(NAN) and core.nao_finito(INF) and core.nao_finito(-INF))

# monitor completo: um PV NaN em P50 num trace nominal dispara phi3
cfg = load_circuit_config("frontal")
tr = cenario_nominal("frontal")
for r in tr.records:
    if r.estado == Phase.P50.name:
        r.valor_mbar = NAN
res = {r.prop_id: r for r in run_monitor(tr, cfg)}
confere("monitor: PV NaN em P50 viola phi3", not res["phi3"].satisfeita)

print()
print("TODOS OS CASOS PASSARAM" if not falhas else f"{len(falhas)} FALHA(S): {falhas}")
sys.exit(1 if falhas else 0)
