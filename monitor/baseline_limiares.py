# -*- coding: utf-8 -*-
"""
baseline_limiares.py -- linhas de base INGENUAS para comparar com o monitor (item 1 das melhorias).

Nao usa monitor_core.py: as comparacoes sao reescritas aqui de proposito, para que o baseline seja independente do
nucleo verificado. Ele so enxerga o que um engenheiro leria direto da receita e do rotulo, ciclo a ciclo:

  veredito_limiares  janela MIN <= v < MAX nas fases com janela; perda v <= TARGET em P30/P60; rotulo ID_FALHA = codigo 102
                     (parada no nivelamento). Sem tempo, sem grafo de transicoes, sem phi9 (duracao do ciclo).
  SPC                controle estatistico de processo: para cada circuito e fase com janela, media +- 3 sigma dos ciclos SEM FALHA
                     da primeira metade cronologica (conjunto de projeto); fora disso = alarme. Sem rotulo, sem limites da receita.

Os dois devolvem (alarme: bool, motivos: set[str]) por ciclo, no mesmo formato de flags do monitor.
"""
from __future__ import annotations

import math
import statistics

import receita_sql
import validar_dados_reais as V


def veredito_limiares(valores: str, parametros: dict, id_falha: str, id_falha_nivelamento: str):
    pv = V.parse_valores_pv(valores)
    motivos = set()
    for fase in receita_sql.fases_com_janela(parametros):
        if fase in pv and not (parametros[fase]["min"] <= pv[fase] < parametros[fase]["max"]):
            motivos.add(f"janela_{fase}")
    for fase in receita_sql.fases_com_perda_maxima(parametros):
        if fase in pv and pv[fase] > parametros[fase]["target"]:
            motivos.add(f"perda_{fase}")
    if str(id_falha) == str(id_falha_nivelamento):
        motivos.add("rotulo_102")
    return bool(motivos), motivos


def ajustar_spc(ciclos_projeto, sigmas: float = 3.0) -> dict:
    """`ciclos_projeto`: lista de dicts de analise_dumps.avaliar_tudo (so os de projeto). Usa os sem falha (rotulo do CLP).
    Devolve {(circuito, fase): (media, desvio_padrao, n)}; fases com janela na revisao do ciclo."""
    amostras = {}
    for c in ciclos_projeto:
        if c["falha"]:
            continue
        pv = V.parse_valores_pv(c["valores"])
        for fase in receita_sql.fases_com_janela(c["par_d"]):
            if fase in pv:
                amostras.setdefault((c["proc"], fase), []).append(pv[fase])
    return {k: (statistics.fmean(v), statistics.pstdev(v), len(v)) for k, v in amostras.items() if len(v) >= 2}


def veredito_spc(valores: str, circuito: str, parametros: dict, modelo: dict, sigmas: float = 3.0):
    pv = V.parse_valores_pv(valores)
    motivos = set()
    for fase in receita_sql.fases_com_janela(parametros):
        m = modelo.get((circuito, fase))
        if m is None or fase not in pv:
            continue
        mu, sd, _n = m
        if sd == 0.0:
            if pv[fase] != mu:
                motivos.add(f"spc_{fase}")
        elif abs(pv[fase] - mu) > sigmas * sd:
            motivos.add(f"spc_{fase}")
    return bool(motivos), motivos
