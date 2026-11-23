# -*- coding: utf-8 -*-
"""
tests/test_online_vs_lote.py -- item 8: equivalencia entre o MonitorOnline (evento a evento, com ticks) e a avaliacao em LOTE do traco completo.

Propriedade (veredito): para qualquer traco de UM ciclo (circuito, passos validos ou nao, duracoes, valores publicados), o conjunto de propriedades violadas
e a primeira posicao violada de cada uma, calculados pelo monitor online alimentado com ticks, sao iguais aos de `avalia_lote`, que
chama as MESMAS funcoes do nucleo (monitor_core) UMA vez sobre o traco completo.

`avalia_lote` esta escrita aqui, independente de online_monitor.py (nao reusa a classe), so com a especificacao:
  - ao SAIR de cada passo de janela/perda, o ultimo valor publicado ate entao para aquele passo passa por check_janela_na_fase / check_perda_maxima;
  - phi4: durations com t_out = instante da proxima troca de passo (o ultimo passo fecha em t_fim);
  - phi6: check_transicoes_validas sobre a lista completa;
  - phi5: P20 -> primeiro P110 DEPOIS de P20 (ou, sem ele, t_fim - entrada de P20) contra t_ciclo_max.

Rodar:  python tests/test_online_vs_lote.py            (Hypothesis, 400 exemplos)
        python tests/test_online_vs_lote.py 2000       (mais exemplos)
Requer hypothesis (so aqui; ver requirements-dev.txt). NAO e executado por main.py.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hypothesis import HealthCheck, assume, given, settings, strategies as st  # noqa: E402

import monitor_core as core  # noqa: E402
import online_monitor as om  # noqa: E402
import plc_model as plc  # noqa: E402

TICK_S = 0.5
PROP_JANELA = {20: "janela_P20", 50: "phi3", 80: "phi1", 90: "janela_P90"}
PROP_PERDA = {30: "perda_P30", 60: "perda_P60"}


# --------------------------------------------------------------------------------------- #
# Avaliacao em lote do traco completo (so a especificacao; chama o nucleo uma vez)
# --------------------------------------------------------------------------------------- #
def avalia_lote(circuito, par, eventos, t_fim, t_ciclo_max):
    t_max = plc.vetor_t_max(par)
    ef, et = plc.arestas_para_nucleo(circuito, par)
    janelas = {p: (par[f"P{p}"]["min"], par[f"P{p}"]["max"]) for p in PROP_JANELA
               if par.get(f"P{p}", {}).get("ativo") and "min" in par[f"P{p}"] and "max" in par[f"P{p}"]}
    perdas = {p: par[f"P{p}"]["target"] for p in PROP_PERDA
              if par.get(f"P{p}", {}).get("ativo") and "target" in par[f"P{p}"] and "min" not in par[f"P{p}"]}
    passos, t_in, t_out, valor_na_saida = [], [], [], []
    pv = {}
    for ev in sorted(eventos, key=lambda e: e.t):          # sorted e estavel: empates mantem a ordem original
        if ev.tipo == "resultado" and ev.passo is not None:
            pv[int(ev.passo)] = float(ev.valor)
        elif ev.tipo == "passo":
            if passos:
                t_out[-1] = ev.t
                valor_na_saida[-1] = pv.get(plc.PASSOS[passos[-1]])
            passos.append(plc.IDX[int(ev.valor)])
            t_in.append(ev.t)
            t_out.append(None)
            valor_na_saida.append(None)
    props = {}
    n = len(passos)
    if n == 0:
        return props
    # valores (todos os passos fechados por uma troca; o ultimo, aberto, nao tem valor de saida -- ver docstring)
    for i in range(n - 1):
        p = plc.PASSOS[passos[i]]
        v = valor_na_saida[i]
        if v is None:
            continue
        if p in janelas and core.check_janela_na_fase(1, [0], [v], 0, *janelas[p])[0] == 1:
            props.setdefault(PROP_JANELA[p], i)
        if p in perdas and core.check_perda_maxima(1, [0], [v], 0, perdas[p])[0] == 1:
            props.setdefault(PROP_PERDA[p], i)
    tout = [t_fim if x is None else x for x in t_out]
    v4, i4, _o, _l = core.check_phi4_duracao_fases(n, passos, t_in, tout, t_max, plc.NUM_PASSOS)
    if v4 == 1 and i4 >= 0:
        props.setdefault("phi4", i4)
    v6, i6, _o, _l = core.check_transicoes_validas(n, passos, ef, et, len(ef), plc.IDX[10])
    if v6 == 1:
        props.setdefault("phi6", i6)
    if t_ciclo_max is not None and plc.IDX[20] in passos:
        # especificacao: o fim do ciclo e um P110 DEPOIS da primeira entrada em P20; sem ele o prazo corre ate t_fim (fim pendente)
        if plc.IDX[110] in passos[passos.index(plc.IDX[20]) + 1:]:
            v5 = core.check_phi5_duracao_ciclo(n, passos, t_in, tout, plc.IDX[20], plc.IDX[110], t_ciclo_max)[0]
        else:
            v5 = 1 if (t_fim - t_in[passos.index(plc.IDX[20])]) > t_ciclo_max else 0
        if v5 == 1:
            props.setdefault("phi5", -1)
    return props


# --------------------------------------------------------------------------------------- #
# Online: alimentado evento a evento, com ticks (mesma convencao de main_online.roda)
# --------------------------------------------------------------------------------------- #
def avalia_online(circuito, par, eventos, t_fim, t_ciclo_max, tick=TICK_S):
    mon = om.MonitorOnline(circuito, par, t_ciclo_max=t_ciclo_max)
    agora = 0.0
    for ev in sorted(eventos, key=lambda e: e.t):
        while agora + tick < ev.t:
            agora += tick
            mon.tick(agora)
        agora = max(agora, ev.t)
        mon.evento(ev)
    while agora < t_fim:
        agora = min(agora + tick, t_fim)
        mon.tick(agora)
    return mon, {v.prop for v in mon.violacoes}


# --------------------------------------------------------------------------------------- #
# Geradores
# --------------------------------------------------------------------------------------- #
PASSOS_QUALQUER = list(plc.PASSOS)


@st.composite
def tracos(draw):
    circuito = draw(st.sampled_from(["frontal", "traseira"]))
    par = om.parametros_da_config(circuito)
    ativos = plc.passos_ativos(par)
    nominal = [p for p in (10, 15, 20, 30, 40, 42, 50, 60, 70, 72, 80, 85, 90, 100, 110, 120, 130, 135)
               if p not in plc.PASSOS_DE_RECEITA or p in ativos]
    modo = draw(st.sampled_from(["nominal", "truncado", "removido", "trocado", "livre"]))
    if modo == "nominal":
        caminho = nominal
    elif modo == "truncado":
        caminho = nominal[: draw(st.integers(2, len(nominal)))]
    elif modo == "removido":
        k = draw(st.integers(2, len(nominal) - 1))
        caminho = nominal[:k] + nominal[k + 1:]
    elif modo == "trocado":
        k = draw(st.integers(2, len(nominal) - 1))
        caminho = nominal[:k] + [draw(st.sampled_from(PASSOS_QUALQUER))] + nominal[k + 1:]
    else:
        caminho = [10] + draw(st.lists(st.sampled_from(PASSOS_QUALQUER), min_size=1, max_size=10))
    # nunca volta a P10 no meio (um segundo P10 apos passo final fecharia o ciclo -- fora do escopo desta propriedade)
    caminho = [caminho[0]] + [p for p in caminho[1:] if p != 10]
    eventos = []
    t = draw(st.floats(0.0, 5.0))
    for passo in caminho:
        esperado = plc.tempo_esperado_s(passo, par) or 3.0
        dur = esperado * draw(st.sampled_from([0.0, 0.3, 0.9, 1.0, 1.1, 1.3, 1.6, 2.5])) + draw(st.floats(0.0, 2.0))
        eventos.append(om.Evento(t, "passo", float(passo)))
        info = par.get(f"P{passo}", {})
        if passo in (20, 30, 50, 60, 80, 90) and info:
            for _ in range(draw(st.integers(0, 2))):
                lim = [x for x in (info.get("min"), info.get("max"), info.get("target")) if x is not None]
                base = draw(st.sampled_from(lim)) if lim else 0.0
                v = draw(st.one_of(st.just(base), st.just(base - 0.01), st.just(base + 0.01),
                                   st.floats(-50.0, 3000.0, allow_nan=False, allow_infinity=False)))
                eventos.append(om.Evento(t + dur * draw(st.floats(0.0, 1.0)), "resultado", v, passo))
        t += dur
    t_fim = t + draw(st.floats(0.0, 20.0))
    return circuito, par, eventos, t_fim


def _comparar(circuito, par, eventos, t_fim):
    t_ciclo_max = plc.t_ciclo_max_analitico(par)
    lote = avalia_lote(circuito, par, eventos, t_fim, t_ciclo_max)
    mon, online = avalia_online(circuito, par, eventos, t_fim, t_ciclo_max)
    return set(lote), online, lote, mon


def p110_antes_de_p20(eventos):
    """True se, no traco, aparece P110 antes da primeira entrada em P20 (ordem ja ilegal para phi6)."""
    passos = [int(e.valor) for e in sorted(eventos, key=lambda e: e.t) if e.tipo == "passo"]
    return 110 in passos and 20 in passos and passos.index(110) < passos.index(20)


def _msg(circuito, t_fim, eventos, lote_set, online_set, mon):
    return (f"props diferentes: lote={sorted(lote_set)} online={sorted(online_set)}\ncircuito={circuito} t_fim={t_fim}\n"
            + "\n".join(f"  t={e.t:.3f} {e.tipo} {e.valor} {e.passo}" for e in sorted(eventos, key=lambda e: e.t))
            + "\n" + "\n".join(f"  online: {v.prop} passo={v.passo} t_det={v.t_deteccao:.2f} {v.detalhe}" for v in mon.violacoes))


# numero de exemplos: variavel EXEMPLOS, ou o 1o argumento numerico (python tests/test_online_vs_lote.py 3000); sob pytest o argv nao conta
N_EXEMPLOS = int(os.environ.get("EXEMPLOS") or (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else 400))

@settings(max_examples=N_EXEMPLOS, deadline=None,
          suppress_health_check=list(HealthCheck), derandomize=False, database=None)
@given(tracos())
def test_veredito_online_igual_lote(tr):
    """O VEREDITO do ciclo (ha ou nao violacao) e igual, para qualquer traco, inclusive os ja ilegais."""
    circuito, par, eventos, t_fim = tr
    lote_set, online_set, lote, mon = _comparar(circuito, par, eventos, t_fim)
    assert bool(lote_set) == bool(online_set), _msg(circuito, t_fim, eventos, lote_set, online_set, mon)


@settings(max_examples=N_EXEMPLOS, deadline=None,
          suppress_health_check=list(HealthCheck), derandomize=False, database=None)
@given(tracos())
def test_propriedades_online_igual_lote(tr):
    """O CONJUNTO de propriedades violadas e igual para qualquer traco (a divergencia da v18, com P110 antes de P20, foi corrigida no online na v19)."""
    circuito, par, eventos, t_fim = tr
    lote_set, online_set, lote, mon = _comparar(circuito, par, eventos, t_fim)
    assert lote_set == online_set, _msg(circuito, t_fim, eventos, lote_set, online_set, mon)


def test_regressao_phi5_com_p110_antes_de_p20():
    """Contraexemplo da v18 (achado pelo Hypothesis): P10, P110, P20, P110 (todos em t = 0, circuito frontal). Antes, o online acusava phi5 (phi9 do artigo) no
    prefixo [10, 110, 20], porque o predicado era "P110 em algum ponto do traco" e o nucleo trata "ciclo que nao terminou" como violacao; o lote, vendo o
    traco completo, nao acusava. Na v19 o online so conta um P110 DEPOIS do P20 como fim do ciclo: online e lote concordam, {phi6}.
    A monotonia sobre prefixos esta em tests/test_online_monotonia.py."""
    par = om.parametros_da_config("frontal")
    ev = [om.Evento(0.0, "passo", 10.0), om.Evento(0.0, "passo", 110.0), om.Evento(0.0, "passo", 20.0), om.Evento(0.0, "passo", 110.0)]
    lote_set, online_set, _l, _m = _comparar("frontal", par, ev, 0.0)
    assert lote_set == online_set == {"phi6"}, (sorted(lote_set), sorted(online_set))


@settings(max_examples=100, deadline=None, suppress_health_check=list(HealthCheck), database=None)
@given(tracos(), st.sampled_from([0.1, 0.5, 1.0, 5.0]))
def test_online_independe_do_tick(tr, tick):
    """O veredito final nao pode depender do periodo do tick (o ultimo tick em t_fim e o evento de saida cobrem os prazos)."""
    circuito, par, eventos, t_fim = tr
    t_ciclo_max = plc.t_ciclo_max_analitico(par)
    _m1, a = avalia_online(circuito, par, eventos, t_fim, t_ciclo_max, tick=TICK_S)
    _m2, b = avalia_online(circuito, par, eventos, t_fim, t_ciclo_max, tick=tick)
    assert a == b, f"tick {TICK_S}: {sorted(a)}; tick {tick}: {sorted(b)}"


if __name__ == "__main__":
    import traceback
    ok = True
    for f in (test_veredito_online_igual_lote, test_propriedades_online_igual_lote, test_online_independe_do_tick, test_regressao_phi5_com_p110_antes_de_p20):
        try:
            f()
            print(f"OK    {f.__name__}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"FALHA {f.__name__}:\n{str(e)[:3500]}")
    sys.exit(0 if ok else 1)
