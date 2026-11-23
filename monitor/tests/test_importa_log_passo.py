# -*- coding: utf-8 -*-
"""Testa importa_log_passo.py com um log SINTETICO no formato assumido do fabricante (`dd/mm/aaaa hh:mm:ss,mmm`; `;`). Rodar: python tests/test_importa_log_passo.py"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import importa_log_passo as imp  # noqa: E402
import online_monitor as om  # noqa: E402
import plc_simulator as sim  # noqa: E402


def escreve_log(cen, caminho, base=datetime(2026, 11, 4, 10, 0, 0)):
    """Uma linha por LEITURA a cada 0,5 s (como um supervisorio), com passo e status; horario no formato brasileiro."""
    ev = sorted((e for e in cen.eventos if e.tipo in ("passo", "status")), key=lambda e: e.t)
    passo = status = 0
    i = 0
    t = ev[0].t if ev and ev[0].tipo == "passo" else min(e.t for e in ev if e.tipo == "passo")   # o log comeca na 1a leitura com passo valido
    t_ini = t
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        f.write("Data/Hora;A0_PASSO;STATUS\r\n")
        while t <= cen.t_fim:
            while i < len(ev) and ev[i].t <= t:
                if ev[i].tipo == "passo":
                    passo = int(ev[i].valor)
                else:
                    status = int(ev[i].valor)
                i += 1
            dh = base + timedelta(seconds=t - t_ini)
            f.write(f"{dh.strftime('%d/%m/%Y %H:%M:%S')},{int(dh.microsecond / 1000):03d};{passo};{status}\r\n")
            t = round(t + 0.5, 3)


def test_ida_e_volta_nominal():
    par = om.parametros_da_config("frontal")
    cen = sim.gera("frontal", par, "nominal")
    log = os.path.join(tempfile.mkdtemp(), "log.csv")
    escreve_log(cen, log)
    ev = imp.importa(log)
    passos_orig = [(e.t, int(e.valor)) for e in sorted(cen.eventos, key=lambda e: e.t) if e.tipo == "passo"]
    passos_imp = [(t, v) for t, tipo, v in ev if tipo == "passo"]
    assert [v for _, v in passos_imp] == [v for _, v in passos_orig], (passos_imp[:6], passos_orig[:6])
    # a 1a leitura do log (t = 0) ja traz o 1o passo; os horarios importados atrasam < 0,5 s (periodo de amostragem do log)
    for (ti, vi), (to, vo) in zip(passos_imp, passos_orig):
        assert vi == vo and -0.0001 <= ti - (to - passos_orig[0][0]) <= 0.5001, (ti, to, vi, vo)


def test_avalia_nominal_sem_violacao_e_ilegal_com_phi6():
    par = om.parametros_da_config("frontal")
    d = tempfile.mkdtemp()
    log = os.path.join(d, "n.csv")
    escreve_log(sim.gera("frontal", par, "nominal"), log)
    _m, viol = imp.avalia(imp.importa(log), "frontal")
    assert not viol, [v.detalhe for v in viol]
    log2 = os.path.join(d, "i.csv")
    escreve_log(sim.gera("frontal", par, "transicao_ilegal", trajeto=[10, 15, 20, 60], desc="x"), log2)
    _m, viol = imp.avalia(imp.importa(log2), "frontal")
    assert "phi6" in {v.prop for v in viol}, [v.prop for v in viol]


def test_cabecalho_desconhecido_da_erro_claro():
    p = os.path.join(tempfile.mkdtemp(), "x.csv")
    open(p, "w").write("a;b\n1;2\n")
    try:
        imp.importa(p)
        raise AssertionError("deveria falhar")
    except ValueError as e:
        assert "nao encontradas" in str(e)


if __name__ == "__main__":
    ok = True
    for f in (test_ida_e_volta_nominal, test_avalia_nominal_sem_violacao_e_ilegal_com_phi6, test_cabecalho_desconhecido_da_erro_claro):
        try:
            f()
            print("OK   ", f.__name__)
        except Exception as e:  # noqa: BLE001
            ok = False
            print("FALHA", f.__name__, repr(e)[:500])
    sys.exit(0 if ok else 1)
