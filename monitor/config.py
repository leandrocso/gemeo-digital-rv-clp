"""
config.py -- Carrega os parametros da receita corrente ("Recipe A", receita 13),
por CIRCUITO, para o monitor SINTETICO (scenarios.py / main.py).

Ate a versao anterior, so os TEMPOS (phi4/phi5) eram configuraveis; os
limiares de phi1-phi3 eram constantes fixas "da maquina". Os dados reais da
receita mostraram que isso estava errado: os limiares MIN/ALVO/MAX TAMBEM sao
parametros de receita -- e ainda por cima DIFEREM por circuito (frontal x
traseira, mesma maquina, cabecas de enchimento diferentes). Por isso TUDO
fica em config_receitaXX.json, com uma secao "frontal" e uma "traseira".

GENERALIZACAO: CircuitConfig guarda `active_sequence` (a sequencia ativa DESTA
receita, lida do JSON) e `janelas` (um dict {fase: (min,max)} de tamanho
VARIAVEL, com uma entrada por fase que tiver janela formal -- na Recipe A:
P20, P50, P80, P90) -- monitor.py itera sobre `janelas` em vez de assumir
um numero fixo de fases. `perdas` guarda a PERDA MAXIMA de P30/P60 (TARGET da
receita, conforme o codigo do CLP -- ver monitor_core.check_perda_maxima).

Duas margens do MONITOR (nao da receita, ver os campos "_margem_phi4" e
"_margem_phi5" no proprio JSON para o raciocinio completo):
  - T_i_max (phi4) = tempo da receita x 1,20 -- tolerancia nossa a jitter
    normal de PLC/K-bus, nao um valor oficial da documentacao da receita.
  - T_ciclo_max (phi5) = soma dos tempos de receita de TODAS as fases ativas
    do trecho automatizado (nao inclui STANDBY nem TRANSIT) x 1,20.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from automaton import ALL_KNOWN_PHASES, NUM_PHASES, Phase

_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config_receita13.json")

CIRCUITOS_VALIDOS = ("frontal", "traseira")


@dataclass
class CircuitConfig:
    """Parametros de UM circuito (frontal ou traseira) da receita corrente."""

    nome: str
    active_sequence: list           # list[Phase] -- sequencia ativa DESTA receita (ver automaton.build_active_sequence)
    janelas: dict                   # {codigo_fase (str): (min, max)} -- uma entrada por fase ativa com janela formal
    perdas: dict                    # {codigo_fase (str): perda_maxima} -- P30/P60 (TARGET = perda maxima, ver
                                     # monitor_core.check_perda_maxima)
    t_max_por_fase: list            # NUM_PHASES posicoes, indexadas por automaton.Phase
    t_ciclo_max: float              # phi5 -- trecho automatizado, com margem
    codigo_falha_nivelamento: int   # phi2 -- codigo de ID_FALHA que o
                                     # equipamento usa para "falha de
                                     # nivelamento" NESTE circuito (tab_falhas_processo)


def load_circuit_config(circuito: str, path: str | None = None) -> CircuitConfig:
    """Le config_receitaXX.json e devolve os parametros do `circuito` pedido.

    circuito: "frontal" ou "traseira".
    """
    if circuito not in CIRCUITOS_VALIDOS:
        raise ValueError(f"circuito desconhecido: {circuito!r} (use {CIRCUITOS_VALIDOS!r})")

    path = path or _CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    bloco = raw[circuito]

    active_sequence = [Phase[nome] for nome in bloco["sequencia_ativa"]]

    janelas = {}
    for fase, j in bloco["janelas_mbar"].items():
        janelas[fase] = (float(j["min"]), float(j["max"]))

    perdas = {fase: float(v) for fase, v in bloco.get("perdas_maximas_mbar", {}).items()
              if not fase.startswith("_")}

    # Converte o dict {nome_da_fase: t_max} para uma lista indexada por posicao
    # -- formato de tamanho fixo, pro-C, igual ao usado em versoes anteriores.
    t_max_por_fase = [0.0] * NUM_PHASES
    for phase in ALL_KNOWN_PHASES:
        t_max_por_fase[int(phase)] = float(bloco["t_max_por_fase_s"][phase.name])

    return CircuitConfig(
        nome=circuito,
        active_sequence=active_sequence,
        janelas=janelas,
        perdas=perdas,
        t_max_por_fase=t_max_por_fase,
        t_ciclo_max=float(bloco["t_ciclo_max_s"]),
        codigo_falha_nivelamento=int(bloco["codigo_falha_nivelamento"]),
    )
