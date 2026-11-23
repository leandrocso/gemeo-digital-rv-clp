# -*- coding: utf-8 -*-
"""
guarda.py -- GUARDA EXPLICITA das condicoes "guarded safety" (Fase 3, v20).

Camada NOVA sobre `monitor_core.py`: nao altera nenhuma funcao do nucleo; as funcoes `check_*_guardado` CHAMAM as `check_*`
antigas e so decidem QUANDO a obrigacao existe. Espelho exato de `c/guarda.c` (provado no ESBMC em `c/harness_guarda.c`).

Paralelo com a Fig. 4 de Morse et al. (SoSyM 2013): la a flag `looking` liga a checagem so no trecho em que ela faz sentido,
G(looking -> psi). Aqui a guarda liga o prazo de um passo so quando ha prazo e a troca de passo ja foi publicada ao PC:
G(guarda_ativa -> o passo sai dentro do prazo).

Guarda de cada condicao (nomes do codigo; nomes do artigo em propriedades.py):
  phi4 (artigo phi8, prazo por passo)   guarda_ativa(EstadoGuarda): 0 se o passo NAO tem prazo (STANDBY, TRANSIT, P0, P10, P15, P42:
                                          limite finito >= SEM_PRAZO) ou se o passo esta na JANELA DE PUBLICACAO (tempo no passo < atraso;
                                          1 s no CLP, TMR_DV_PASSO_DELAY)
  phi5 (artigo phi9, prazo do ciclo)    guarda_phi9: o relogio so existe depois de ent(P20) (STANDBY/TRANSIT ficam fora do trecho)
  janela_*, perda_* (artigo phi1..phi6) guarda_fase_presente: so obriga quando o traco passa pela fase (at(p))
guarda == 0 -> a condicao nao acusa violacao; guarda == 1 -> resultado IGUAL ao da condicao sem guarda.

A janela de publicacao nao muda nenhum resultado: o atraso de 1 s ja esta SOMADO ao prazo (plc_model.vetor_t_max = t x margem +
atraso), logo um passo dentro da janela nunca estoura (precondicao: limite >= atraso). Ela explicita de onde vem o +1 s.
"""
from __future__ import annotations

from dataclasses import dataclass

import monitor_core as core

SEM_PRAZO = 1.0e9       # = plc_model.LIMITE_SEM_PRAZO = GUARDA_SEM_PRAZO em c/guarda.h
_NAN = float("nan")


@dataclass
class EstadoGuarda:
    """O que a guarda de phi4 precisa saber de UM passo: o prazo dele, ha quanto tempo ele esta ativo e o atraso de publicacao."""
    limite: float                  # t_max do passo (SEM_PRAZO se nao tem prazo)
    t_no_passo: float = _NAN       # tempo desde a entrada no passo (NaN = desconhecido -> a janela nao se aplica)
    atraso: float = 0.0            # atraso de publicacao (s): plc_model.ATRASO_PUBLICACAO_S online, 0.0 no lote


def guarda_prazo(limite: float) -> int:
    if core.nao_finito(limite):
        return 1                   # limite invalido: a guarda fica ligada e o nucleo reprova
    return 1 if limite < SEM_PRAZO else 0


def guarda_publicacao(t_no_passo: float, atraso: float) -> int:
    if atraso > 0.0 and t_no_passo < atraso:
        return 0                   # janela de publicacao: o PC ainda pode estar vendo o passo anterior
    return 1


def guarda_ativa(estado: EstadoGuarda) -> int:
    """1 quando a checagem de prazo deve valer; 0 em passo sem prazo (STANDBY, TRANSIT, ...) e na janela de publicacao."""
    if guarda_prazo(estado.limite) == 0:
        return 0
    return guarda_publicacao(estado.t_no_passo, estado.atraso)


def guarda_phi8_dispensa(s, t_in, t_out, t_max_por_fase, num_estados, atraso) -> int:
    """1 se a posicao NAO gera obrigacao: entrada normal (estado valido, tempos e limite finitos, passo que saiu) e guarda == 0.
    Entrada anormal nunca e dispensada: o nucleo continua acusando NaN/infinito, estado invalido e passo que nunca saiu."""
    if s < 0 or s >= num_estados:
        return 0
    limite = t_max_por_fase[s]
    if core.nao_finito(t_in) or core.nao_finito(t_out) or core.nao_finito(limite):
        return 0
    if t_out == core.TIMESTAMP_INEXISTENTE:
        return 0
    return 1 if guarda_ativa(EstadoGuarda(limite, t_out - t_in, atraso)) == 0 else 0


def check_phi8_guardado(n, states, t_in, t_out, t_max_por_fase, num_estados=core.NUM_PHASES, atraso=0.0):
    """phi4 (artigo phi8) como G(guarda -> prazo). Mesmos argumentos e retorno de core.check_phi4_duracao_fases + atraso."""
    i = 0
    while i < n:
        if not guarda_phi8_dispensa(states[i], t_in[i], t_out[i], t_max_por_fase, num_estados, atraso):
            r = core.check_phi4_duracao_fases(1, [states[i]], [t_in[i]], [t_out[i]], t_max_por_fase, num_estados)
            if r[0] == 1:
                return (1, i, r[2], r[3])      # o nucleo viu um traco de 1 registro: devolve a posicao real
        i = i + 1
    return (0, -1, 0.0, 0.0)


def guarda_fase_presente(n, states, idx_fase) -> int:
    i = 0
    while i < n:
        if states[i] == idx_fase:
            return 1
        i = i + 1
    return 0


def guarda_phi9(n, states, idx_fase_inicio) -> int:
    return guarda_fase_presente(n, states, idx_fase_inicio)


def check_phi9_guardado(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max):
    """phi5 (artigo phi9) como G(ent(P20) -> prazo do ciclo). Guarda 0 -> (0, -1, 0.0, t_ciclo_max), como o nucleo."""
    if not guarda_phi9(n, states, idx_fase_inicio):
        return (0, -1, 0.0, t_ciclo_max)
    return core.check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max)


def check_janela_guardada(n, states, valor, idx_fase, minimo, maximo):
    if not guarda_fase_presente(n, states, idx_fase):
        return (0, -1, 0.0, maximo)
    return core.check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo)


def check_perda_guardada(n, states, valor, idx_fase, limite):
    if not guarda_fase_presente(n, states, idx_fase):
        return (0, -1, 0.0, limite)
    return core.check_perda_maxima(n, states, valor, idx_fase, limite)
