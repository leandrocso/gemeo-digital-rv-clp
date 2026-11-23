"""
main_online.py -- Exercita o MONITOR ONLINE (phi4/phi6 sobre o fluxo de passos do
CLP) contra o SIMULADOR do CLP, nos dois circuitos.

Uso:
    python main_online.py

IMPORTANTE: o fluxo e SIMULADO (nao ha comunicacao com o CLP). O resultado
mostra que o monitor aceita os caminhos legitimos (nominal, falha, aborto,
timeout) e rejeita os ilegitimos, e mede o atraso de deteccao dos prazos --
nao valida o comportamento da maquina real.
"""

from __future__ import annotations

import statistics

import plc_model as plc
from online_monitor import MonitorOnline, parametros_da_config
from plc_simulator import gera

PASSO_TICK_S = 0.5     # periodo do relogio do monitor (tick)


def roda(circuito: str, cen, parametros):
    mon = MonitorOnline(circuito, parametros, t_ciclo_max=plc.t_ciclo_max_analitico(parametros))
    agora = 0.0
    novas = []
    for ev in cen.eventos:
        while agora + PASSO_TICK_S < ev.t:
            agora += PASSO_TICK_S
            novas += mon.tick(agora)
        agora = max(agora, ev.t)
        novas += mon.evento(ev)
    while agora < cen.t_fim:
        agora += PASSO_TICK_S
        novas += mon.tick(agora)
    resumo = mon.encerra(agora) if cen.termina_ciclo else None
    viol = list(mon.violacoes)              # ciclo ainda aberto
    for c in mon.ciclos:                    # ciclos ja finalizados dentro do fluxo
        viol += [v for v in c.violacoes if v not in viol]
    return mon, viol, resumo


def cenarios(parametros):
    base = [
        ("nominal", {}),
        ("falha_limite", {"passo": 20, "lado": "max"}),
        ("falha_limite", {"passo": 50, "lado": "max"}),
        ("falha_limite", {"passo": 80, "lado": "max"}),
        ("falha_limite", {"passo": 90, "lado": "max"}),
        ("falha_limite", {"passo": 30}),
        ("falha_limite", {"passo": 60}),
        ("timeout_p80", {}),
        ("aborto_operador", {"passo": 20}),
        ("aborto_operador", {"passo": 50}),
        ("aborto_operador", {"passo": 90}),
        ("aborto_operador", {"passo": 100}),
        ("travado", {"passo": 50}),
        ("travado", {"passo": 60}),
        ("travado", {"passo": 80}),
        ("lento", {"passo": 50}),
        ("transicao_ilegal", {"trajeto": [10, 15, 20, 60], "desc": "P20 -> P60 (pula P30/P40/P50 ativos)"}),
        ("transicao_ilegal", {"trajeto": [10, 15, 20, 30, 40, 50, 80], "desc": "P50 -> P80 (pula P60 ativo)"}),
        ("transicao_ilegal", {"trajeto": [10, 15, 20, 30, 20], "desc": "P30 -> P20 (volta de passo)"}),
        ("transicao_ilegal", {"trajeto": [10, 15, 20, 30, 40, 50, 60, 80, 90, 100, 105],
                              "desc": "entra em P105 (nunca ativado no CLP)"}),
        ("transicao_ilegal", {"trajeto": [10, 15, 20, 30, 40, 50, 60, 70, 80],
                              "desc": "P70 (desativado na receita) aparece no fluxo"}),
        ("transicao_ilegal", {"trajeto": [15, 20, 30], "desc": "ciclo comeca em P15 em vez de P10"}),
    ]
    return base


def main():
    total_esp = det_esp = 0
    fp_nominais = 0
    classes_ok = classes_tot = 0
    latencias = []
    for circuito in ("frontal", "traseira"):
        parametros = parametros_da_config(circuito)
        print()
        print("#" * 100)
        print(f"CIRCUITO {circuito.upper()} (CLP {plc.CIRCUITO_CLP[circuito]}) -- t_max por passo (s): "
              + ", ".join(f"P{p}={plc.vetor_t_max(parametros)[plc.IDX[p]]:.1f}"
                          for p in plc.PASSOS if plc.tempo_esperado_s(p, parametros)))
        print(f"  phi5 analitico (P20 -> P110): {plc.t_ciclo_max_analitico(parametros):.1f} s | "
              f"arestas observaveis: {len(plc.arestas_observaveis(circuito, parametros))}")
        print("#" * 100)
        print(f"{'cenario':<20} {'esperado':<14} {'detectado':<22} {'classe':<22} {'atraso(s)':>9}  veredito")
        print("-" * 100)
        for nome, kw in cenarios(parametros):
            cen = gera(circuito, parametros, nome, **kw)
            mon, viol, resumo = roda(circuito, cen, parametros)
            props = {v.prop for v in viol}
            esperado = set(cen.esperado)
            if esperado:
                total_esp += 1
                ok = esperado.issubset(props)
                det_esp += ok
                atrasos = [v.atraso_s for v in viol if v.prop in esperado and v.atraso_s is not None]
                if cen.t_ocorrencia is not None and atrasos:
                    # latencia contra o instante "real" da anomalia injetada
                    lat = min(v.t_deteccao for v in viol if v.prop in esperado) - cen.t_ocorrencia
                    latencias.append(lat)
                    atraso_txt = f"{lat:.1f}"
                else:
                    atraso_txt = "-"
                veredito = "DETECTADA" if ok else "NAO DETECTADA"
                if props - esperado:
                    veredito += f" (+{sorted(props - esperado)})"
            else:
                veredito = "OK" if not props else f"FALSO POSITIVO {sorted(props)}"
                atraso_txt = "-"
                if props:
                    fp_nominais += 1
            classe = resumo.classe if resumo else "-"
            if cen.classe_esperada is not None and resumo is not None:
                classes_tot += 1
                if resumo.classe == cen.classe_esperada:
                    classes_ok += 1
                else:
                    veredito += f" [classe esperada: {cen.classe_esperada}]"
            rotulo = nome + (f" P{kw['passo']}" if "passo" in kw else "")
            print(f"{rotulo:<20} {str(sorted(esperado)):<14} {str(sorted(props)):<22} {classe:<22} {atraso_txt:>9}  {veredito}")
            if nome == "transicao_ilegal":
                print(f"    -> {cen.descricao}: {[v.detalhe for v in viol if v.prop == 'phi6'][:1]}")

    print()
    print("#" * 100)
    print("METRICAS (fluxo SIMULADO -- nao e a maquina)")
    print("#" * 100)
    print(f"Anomalias injetadas detectadas        : {det_esp}/{total_esp}")
    print(f"Falsos positivos (cenarios legitimos) : {fp_nominais}  (esperado: 0)")
    print(f"Classificacao final do ciclo correta  : {classes_ok}/{classes_tot}")
    if latencias:
        print(f"Atraso de deteccao (prazo/valor)      : mediana {statistics.median(latencias):.1f} s, "
              f"max {max(latencias):.1f} s (tick = {PASSO_TICK_S} s)")


if __name__ == "__main__":
    main()
