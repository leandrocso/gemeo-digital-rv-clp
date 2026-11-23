# -*- coding: utf-8 -*-
"""
nucleo_c.py -- item 7: o MESMO nucleo em C (c/monitor_core.c, o que o ESBMC verifica) chamado por `ctypes`, com a mesma assinatura e o mesmo formato de retorno
de monitor_core.py ((violado, indice_fase, valor_observado, limite)), para o lote (`validar_dados_reais.py --nucleo c`) usar o codigo verificado e nao a copia em Python.

STATUS: EXECUTADO em 05/11/2026. Compilado com clang 23.1.5 (modo MSVC, Build Tools 14.44; as funcoes sao exportadas no link por construir_nucleo_c.py, sem alterar
o monitor_core.c). `validar_dados_reais.py --nucleo c` e `--nucleo py` dao a MESMA matriz TP/FN/FP/TN e arquivos por ciclo identicos (resultados/nucleo_c/).
Uma DLL anterior, gerada com `zig cc`, foi removida pelo Windows Defender (WinError 225) e nao foi usada.

Biblioteca procurada em c/libmonitor_core.dll (Windows), .so (Linux) ou .dylib (macOS), ou no caminho em RV_LIB_NUCLEO.
"""
from __future__ import annotations

import ctypes
import os
import platform

AQUI = os.path.dirname(os.path.abspath(__file__))

# Constantes que o C espera (ver c/monitor_core.h); NUM_PHASES = 13, TIMESTAMP_INEXISTENTE = -1.0
TIMESTAMP_INEXISTENTE = -1.0


class _CheckResult(ctypes.Structure):
    _fields_ = [("violado", ctypes.c_int), ("indice_fase", ctypes.c_int),
                ("valor_observado", ctypes.c_double), ("limite", ctypes.c_double)]


def _caminho():
    env = os.environ.get("RV_LIB_NUCLEO")
    if env:
        return env
    ext = {"Windows": ".dll", "Darwin": ".dylib"}.get(platform.system(), ".so")
    return os.path.join(AQUI, "c", "libmonitor_core" + ext)


def carrega():
    p = _caminho()
    if not os.path.isfile(p):
        raise FileNotFoundError(f"biblioteca do nucleo em C nao encontrada: {p}. Rode `python construir_nucleo_c.py` (precisa de um compilador C).")
    return ctypes.CDLL(p)


_lib = None


def _L():
    global _lib
    if _lib is None:
        lib = carrega()
        i, d, pi, pd = ctypes.c_int, ctypes.c_double, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_double)
        lib.nao_finito.argtypes, lib.nao_finito.restype = [d], i
        lib.check_janela_na_fase.argtypes = [i, pi, pd, i, d, d]
        lib.check_perda_maxima.argtypes = [i, pi, pd, i, d]
        lib.check_falha_nao_reportada.argtypes = [i, i]
        lib.check_phi4_duracao_fases.argtypes = [i, pi, pd, pd, pd, i]
        lib.check_transicoes_validas.argtypes = [i, pi, pi, pi, i, i]
        lib.check_phi5_duracao_ciclo.argtypes = [i, pi, pd, pd, i, i, d]
        lib.check_phi6_sequencia_ativa.argtypes = [i, pi, pi, i]
        for nome in ("check_janela_na_fase", "check_perda_maxima", "check_falha_nao_reportada", "check_phi4_duracao_fases",
                     "check_transicoes_validas", "check_phi5_duracao_ciclo", "check_phi6_sequencia_ativa"):
            getattr(lib, nome).restype = _CheckResult
        _lib = lib
    return _lib


def _ints(xs):
    return (ctypes.c_int * max(1, len(xs)))(*[int(x) for x in xs])


def _dbls(xs):
    return (ctypes.c_double * max(1, len(xs)))(*[float(x) for x in xs])


def _t(r):
    return (int(r.violado), int(r.indice_fase), float(r.valor_observado), float(r.limite))


def nao_finito(x):
    return bool(_L().nao_finito(float(x)))


def check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo):
    return _t(_L().check_janela_na_fase(n, _ints(states), _dbls(valor), idx_fase, float(minimo), float(maximo)))


def check_perda_maxima(n, states, valor, idx_fase, limite):
    return _t(_L().check_perda_maxima(n, _ints(states), _dbls(valor), idx_fase, float(limite)))


def check_falha_nao_reportada(id_falha_ciclo, codigo_falha_proibido):
    return _t(_L().check_falha_nao_reportada(int(id_falha_ciclo), int(codigo_falha_proibido)))


def check_phi4_duracao_fases(n, states, t_in, t_out, t_max_por_fase, num_estados=13):
    return _t(_L().check_phi4_duracao_fases(n, _ints(states), _dbls(t_in), _dbls(t_out), _dbls(t_max_por_fase), num_estados))


def check_transicoes_validas(n, states, edge_from, edge_to, num_edges, inicial):
    return _t(_L().check_transicoes_validas(n, _ints(states), _ints(edge_from), _ints(edge_to), num_edges, inicial))


def check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max):
    return _t(_L().check_phi5_duracao_ciclo(n, _ints(states), _dbls(t_in), _dbls(t_out), idx_fase_inicio, idx_fase_fim, float(t_ciclo_max)))


def check_phi6_sequencia_ativa(n, states, active_sequence, num_active):
    return _t(_L().check_phi6_sequencia_ativa(n, _ints(states), _ints(active_sequence), num_active))


def duracao_ciclo_excede(tempoteste_s, t_ciclo_max, idx_inicio=2, idx_fim=3):
    """phi9 no LOTE chamando check_phi5_duracao_ciclo do C: o ciclo vira um traco de 2 registros (inicio em t = 0, fim em t = TEMPOTESTE).
    Equivale a `nao_finito(tt) or tt > t_ciclo_max` (a comparacao direta que o lote em Python faz), mas pelo codigo verificado."""
    return check_phi5_duracao_ciclo(2, [idx_inicio, idx_fim], [0.0, float(tempoteste_s)], [float(tempoteste_s), float(tempoteste_s)],
                                    idx_inicio, idx_fim, t_ciclo_max)[0] == 1
