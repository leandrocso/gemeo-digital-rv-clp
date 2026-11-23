# -*- coding: utf-8 -*-
"""
tests/test_online_monotonia.py -- item 3 (v19): o monitor online emite violacoes IRREVOGAVEIS e CORRETAS sobre prefixos.

Um monitor de runtime verification de propriedades de seguranca (G ...) e de prazo (F<=T ...) precisa de veredito monotono (semantica de tres valores):
uma violacao emitida sobre um prefixo do traco nunca e revertida por extensoes dele. Aqui isso e testado de tres formas:
  1. caso minimo (P10, P110, P20, P110): phi9 (codigo `phi5`) nao pode ser acusada enquanto o ciclo iniciado em P20 ainda esta dentro do prazo;
  2. APPEND-ONLY: a lista `monitor.violacoes` so cresce e nunca muda uma entrada ja emitida;
  3. EQUIVALENCIA SOBRE PREFIXOS + MONOTONIA: para cada prefixo (eventos 1..k, avaliado em t = t_k), o conjunto de propriedades violadas do online
     e igual ao da avaliacao em lote sobre o mesmo prefixo (`avalia_lote`, de test_online_vs_lote.py), e o conjunto em lote cresce com o prefixo.

Rodar:  python -m pytest tests/test_online_monotonia.py      ou      python tests/test_online_monotonia.py [N_EXEMPLOS]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hypothesis import HealthCheck, given, settings  # noqa: E402

import online_monitor as om  # noqa: E402
import plc_model as plc  # noqa: E402
from test_online_vs_lote import TICK_S, avalia_lote, tracos  # noqa: E402

N_EXEMPLOS = int(os.environ.get("EXEMPLOS") or (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else 400))


def _props(mon):
    return {v.prop for v in mon.violacoes}


def test_prefixo_p10_p110_p20_nao_acusa_phi9():
    """Caso minimo achado pelo Hypothesis. No prefixo [P10, P110, P20] (todos em t = 0) o ciclo iniciado em P20 tem 0 s: dentro do prazo. phi9 NAO pode ser acusada."""
    par = om.parametros_da_config("frontal")
    tmax = plc.t_ciclo_max_analitico(par)
    mon = om.MonitorOnline("frontal", par, t_ciclo_max=tmax)
    emitidas = []
    for passo in (10, 110, 20):
        emitidas += mon.evento(om.Evento(0.0, "passo", float(passo)))
    assert "phi5" not in {v.prop for v in emitidas}, [v.detalhe for v in emitidas]
    emitidas += mon.evento(om.Evento(0.0, "passo", 110.0))
    assert "phi5" not in _props(mon), "o segundo P110 fecha o ciclo em 0 s: sem violacao de prazo"
    assert "phi6" in _props(mon), "10 -> 110 continua violando a relacao de transicao"


def test_phi9_prazo_estourado_e_irrevogavel():
    """Com P20 aberto e o fim pendente, phi9 e acusada quando o prazo estoura e a acusacao persiste, mesmo que o fim chegue depois (duracao so cresce)."""
    par = om.parametros_da_config("frontal")
    tmax = plc.t_ciclo_max_analitico(par)
    mon = om.MonitorOnline("frontal", par, t_ciclo_max=tmax)
    mon.evento(om.Evento(0.0, "passo", 10.0))
    mon.evento(om.Evento(1.0, "passo", 20.0))
    assert "phi5" not in _props(mon)
    mon.tick(1.0 + tmax + 0.5)
    assert "phi5" in _props(mon), "prazo estourado com o fim pendente deve ser acusado"
    antes = [(v.prop, v.t_deteccao, v.detalhe) for v in mon.violacoes]
    mon.evento(om.Evento(1.0 + tmax + 5.0, "passo", 110.0))
    depois = [(v.prop, v.t_deteccao, v.detalhe) for v in mon.violacoes]
    assert depois[:len(antes)] == antes and "phi5" in {p for p, _t, _d in depois}


@settings(max_examples=N_EXEMPLOS, deadline=None, suppress_health_check=list(HealthCheck), derandomize=False, database=None)
@given(tracos())
def test_monotonia_e_equivalencia_sobre_prefixos(tr):
    circuito, par, eventos, t_fim = tr
    tmax = plc.t_ciclo_max_analitico(par)
    evs = sorted(eventos, key=lambda e: e.t)
    mon = om.MonitorOnline(circuito, par, t_ciclo_max=tmax)
    agora, vistos, lote_ant = 0.0, [], set()
    for k, ev in enumerate(evs, 1):
        while agora + TICK_S < ev.t:
            agora += TICK_S
            mon.tick(agora)
        agora = max(agora, ev.t)
        mon.evento(ev)
        atual = [(v.prop, v.t_deteccao, v.passo, v.detalhe) for v in mon.violacoes]
        assert atual[:len(vistos)] == vistos, f"violacao ja emitida foi alterada/removida apos o evento {k}"   # append-only
        vistos = atual
        lote = set(avalia_lote(circuito, par, evs[:k], ev.t, tmax))
        assert _props(mon) == lote, (f"prefixo de {k} eventos (t = {ev.t:.3f}): online={sorted(_props(mon))} lote={sorted(lote)}\n"
                                     + "\n".join(f"  t={e.t:.3f} {e.tipo} {e.valor} {e.passo}" for e in evs[:k]))
        assert lote_ant <= lote, f"violacao do lote sobre o prefixo foi revertida ao estender o traco: {sorted(lote_ant - lote)}"
        lote_ant = lote


if __name__ == "__main__":
    import traceback
    ok = True
    for f in (test_prefixo_p10_p110_p20_nao_acusa_phi9, test_phi9_prazo_estourado_e_irrevogavel, test_monotonia_e_equivalencia_sobre_prefixos):
        try:
            f(); print(f"OK    {f.__name__}")
        except Exception:  # noqa: BLE001
            ok = False; print(f"FALHA {f.__name__}:\n" + traceback.format_exc()[-3000:])
    sys.exit(0 if ok else 1)
