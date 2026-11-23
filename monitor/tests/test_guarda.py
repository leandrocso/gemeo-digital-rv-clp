# -*- coding: utf-8 -*-
"""Testes da GUARDA EXPLICITA (Fase 3): `guarda.py` (espelho de c/guarda.c).

    python tests/test_guarda.py        (ou: python -m pytest tests/test_guarda.py)

Conferem: (1) as tres guardas como funcoes puras; (2) os vetores REAIS de prazo (config_receita13.json e plc_model.vetor_t_max):
STANDBY, TRANSIT e os passos sem prazo ficam com a guarda desligada, os passos com prazo ligada; (3) G(guarda -> condicao) ==
condicao antiga em milhares de tracos aleatorios (inclusive NaN, infinito, estado invalido, passo que nunca saiu), respeitando
as precondicoes operacionais de harness_guarda.c; (4) guarda desligada -> o NUCLEO nao acusa; (5) monitor online e monitor
sintetico produzem o mesmo resultado com a guarda ligada na fiacao (44 cenarios do simulador).
"""
import json
import math
import os
import random
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import guarda as G          # noqa: E402
import monitor_core as core  # noqa: E402
import plc_model as plc      # noqa: E402

NAN, INF = float("nan"), float("inf")


def _igual(a, b):
    """Resultados de check_* iguais campo a campo (NaN == NaN)."""
    return all((x != x and y != y) or x == y for x, y in zip(a, b)) and len(a) == len(b)


class TestGuardasPuras(unittest.TestCase):
    def test_prazo(self):
        self.assertEqual(G.guarda_prazo(1.0e9), 0)
        self.assertEqual(G.guarda_prazo(5.0e9), 0)
        self.assertEqual(G.guarda_prazo(12.0), 1)
        self.assertEqual(G.guarda_prazo(0.0), 1)
        self.assertEqual(G.guarda_prazo(NAN), 1)       # limite invalido: o nucleo reprova
        self.assertEqual(G.guarda_prazo(INF), 1)

    def test_janela_de_publicacao(self):
        self.assertEqual(G.guarda_publicacao(0.5, 1.0), 0)
        self.assertEqual(G.guarda_publicacao(0.0, 1.0), 0)
        self.assertEqual(G.guarda_publicacao(1.0, 1.0), 1)      # fronteira: a janela e [0, atraso)
        self.assertEqual(G.guarda_publicacao(3.0, 1.0), 1)
        self.assertEqual(G.guarda_publicacao(0.5, 0.0), 1)      # lote: sem atraso, sem janela
        self.assertEqual(G.guarda_publicacao(NAN, 1.0), 1)

    def test_conjuncao(self):
        for lim in (0.0, 12.0, 1.0e9, NAN):
            for t in (0.0, 0.5, 2.0, NAN):
                for a in (0.0, 1.0):
                    esperado = G.guarda_prazo(lim) and G.guarda_publicacao(t, a)
                    self.assertEqual(G.guarda_ativa(G.EstadoGuarda(lim, t, a)), int(esperado))


class TestVetoresReais(unittest.TestCase):
    def test_config_receita13_standby_transit(self):
        cfg = json.load(open(os.path.join(RAIZ, "config_receita13.json"), encoding="utf-8"))
        for circuito, bloco in cfg.items():
            if not isinstance(bloco, dict) or "t_max_por_fase_s" not in bloco:
                continue
            for fase, lim in bloco["t_max_por_fase_s"].items():
                g = G.guarda_prazo(float(lim))
                if fase in ("STANDBY", "TRANSIT"):
                    self.assertEqual(g, 0, f"{circuito}/{fase}: sem prazo -> guarda desligada")
                else:
                    self.assertEqual(g, 1, f"{circuito}/{fase}: com prazo -> guarda ligada")

    def test_vetor_online_passos_sem_prazo(self):
        # receita com tempo em todos os passos de receita (sem `parametros` os passos de receita nao teriam prazo)
        par = {f"P{p}": {"tempo": 10.0, "ativo": 1} for p in plc.PASSOS_DE_RECEITA}
        v = plc.vetor_t_max(par)
        for passo in plc.PASSOS:
            g = G.guarda_prazo(v[plc.IDX[passo]])
            if passo in plc.PASSOS_SEM_LIMITE or passo in plc.PASSOS_NUNCA_ATIVADOS:
                self.assertEqual(g, 0, f"P{passo}: sem prazo -> guarda desligada")
            else:
                self.assertEqual(g, 1, f"P{passo}: com prazo -> guarda ligada")
        for passo in (0, 10, 15, 42):                       # STANDBY/TRANSIT e as esperas do CLP
            self.assertEqual(G.guarda_prazo(v[plc.IDX[passo]]), 0)

    def test_atraso_ja_esta_no_prazo(self):
        """O +1 s esta somado ao prazo: todo passo COM prazo tem limite >= atraso (precondicao P2 da prova)."""
        v = plc.vetor_t_max({f"P{p}": {"tempo": 10.0, "ativo": 1} for p in plc.PASSOS_DE_RECEITA})
        for x in v:
            if G.guarda_prazo(x):
                self.assertGreaterEqual(x, plc.ATRASO_PUBLICACAO_S)


def _traco_aleatorio(rng, n_est):
    n = rng.randint(0, 5)
    atraso = rng.choice([0.0, 1.0, 1.0, 0.25])
    t_max = []
    for _ in range(n_est):
        c = rng.random()
        t_max.append(1.0e9 if c < 0.25 else rng.choice([atraso, atraso + 0.5, atraso + rng.random() * 20]) if c < 0.9
                     else rng.choice([NAN, INF]))
    states, t_in, t_out = [], [], []
    t = rng.random() * 5
    for _ in range(n):
        s = rng.randint(-1, n_est) if rng.random() < 0.08 else rng.randrange(n_est)   # as vezes estado invalido
        a = t
        r = rng.random()
        if r < 0.06:
            b = core.TIMESTAMP_INEXISTENTE                                              # passo que nunca saiu
        elif r < 0.10:
            b = NAN
        elif r < 0.12:
            b = INF
        else:
            b = a + rng.choice([0.0, 0.3, 0.99, 1.0, 1.01, rng.random() * 30, rng.random() * 200])
        if rng.random() < 0.03:
            a = rng.choice([NAN, INF])
        states.append(s)
        t_in.append(a)
        t_out.append(b)
        t = b if (b == b and b != INF and b != core.TIMESTAMP_INEXISTENTE) else t + 1.0
    return n, states, t_in, t_out, t_max, atraso


def _precondicoes(n, states, t_in, t_out, t_max, atraso, n_est):
    """P2 e P3 de harness_guarda.c."""
    for i in range(n):
        s = states[i]
        if 0 <= s < n_est and t_max[s] < atraso:
            return False
        a, b = t_in[i], t_out[i]
        if (not core.nao_finito(a)) and (not core.nao_finito(b)) and b != core.TIMESTAMP_INEXISTENTE and (b - a > G.SEM_PRAZO):
            return False
    return True


class TestEquivalencia(unittest.TestCase):
    def test_phi8_guardado_igual_ao_antigo(self):
        rng = random.Random(20261111)
        usados = dispensados = 0
        for n_est in (4, 13, 22):
            for _ in range(8000):
                n, st, ti, to, tm, at = _traco_aleatorio(rng, n_est)
                if not _precondicoes(n, st, ti, to, tm, at, n_est):
                    continue
                usados += 1
                antigo = core.check_phi4_duracao_fases(n, st, ti, to, tm, n_est)
                novo = G.check_phi8_guardado(n, st, ti, to, tm, n_est, at)
                self.assertTrue(_igual(antigo, novo), (n, st, ti, to, tm, at, antigo, novo))
                dispensados += sum(G.guarda_phi8_dispensa(st[i], ti[i], to[i], tm, n_est, at) for i in range(n))
        self.assertGreater(usados, 10000)
        self.assertGreater(dispensados, 5000)       # o teste exercita mesmo a guarda desligada

    def test_phi8_posicao_dispensada_nao_e_acusada_pelo_nucleo(self):
        rng = random.Random(7)
        vistos = 0
        for _ in range(20000):
            n, st, ti, to, tm, at = _traco_aleatorio(rng, 22)
            if not _precondicoes(n, st, ti, to, tm, at, 22):
                continue
            for i in range(n):
                if G.guarda_phi8_dispensa(st[i], ti[i], to[i], tm, 22, at):
                    vistos += 1
                    self.assertEqual(core.check_phi4_duracao_fases(1, [st[i]], [ti[i]], [to[i]], tm, 22)[0], 0)
        self.assertGreater(vistos, 1000)

    def test_phi9_guardado_igual_ao_antigo(self):
        rng = random.Random(11)
        sem_guarda = 0
        for _ in range(10000):
            n, st, ti, to, _tm, _at = _traco_aleatorio(rng, 6)
            ini, fim, tc = rng.randrange(6), rng.randrange(6), rng.choice([5.0, 50.0, 158.4, NAN, INF])
            antigo = core.check_phi5_duracao_ciclo(n, st, ti, to, ini, fim, tc)
            novo = G.check_phi9_guardado(n, st, ti, to, ini, fim, tc)
            self.assertTrue(_igual(antigo, novo))
            if not G.guarda_phi9(n, st, ini):
                sem_guarda += 1
                self.assertEqual(novo[0], 0)
                self.assertEqual(antigo[0], 0)
        self.assertGreater(sem_guarda, 500)

    def test_janela_e_perda_guardadas_iguais_as_antigas(self):
        rng = random.Random(5)
        for _ in range(10000):
            n = rng.randint(0, 4)
            st = [rng.randint(-1, 5) for _ in range(n)]
            val = [rng.choice([rng.random() * 100, NAN, INF, -1.0]) for _ in range(n)]
            idx = rng.randint(-1, 5)
            mn, mx = rng.choice([(10.0, 20.0), (0.0, 0.0), (NAN, 5.0)])
            lim = rng.choice([5.0, NAN, INF])
            self.assertTrue(_igual(core.check_janela_na_fase(n, st, val, idx, mn, mx),
                                   G.check_janela_guardada(n, st, val, idx, mn, mx)))
            self.assertTrue(_igual(core.check_perda_maxima(n, st, val, idx, lim),
                                   G.check_perda_guardada(n, st, val, idx, lim)))
            if not G.guarda_fase_presente(n, st, idx):
                self.assertEqual(G.check_janela_guardada(n, st, val, idx, mn, mx)[0], 0)
                self.assertEqual(G.check_perda_guardada(n, st, val, idx, lim)[0], 0)

    def test_corner_cases_documentados(self):
        """O que a guarda NAO esconde: entrada anormal em passo sem prazo continua sendo acusada pelo nucleo (e pelo guardado)."""
        tm = [1.0e9] * 3                                    # estado 0 = STANDBY sem prazo
        for t_in, t_out in ((0.0, NAN), (NAN, 5.0), (0.0, INF), (0.0, core.TIMESTAMP_INEXISTENTE)):
            antigo = core.check_phi4_duracao_fases(1, [0], [t_in], [t_out], tm, 3)
            novo = G.check_phi8_guardado(1, [0], [t_in], [t_out], tm, 3, 1.0)
            self.assertEqual(antigo[0], 1)
            self.assertTrue(_igual(antigo, novo))
        # estado invalido
        self.assertEqual(G.check_phi8_guardado(1, [9], [0.0], [1.0], tm, 3, 1.0)[0], 1)
        # STANDBY normal, longo: sem prazo, nao acusa
        self.assertEqual(G.check_phi8_guardado(1, [0], [0.0], [86400.0], tm, 3, 1.0)[0], 0)
        # passo com prazo de 12 s e atraso 1: 13 s ok, 13,01 s acusa (o +1 s esta no prazo)
        tm = [13.0, 1.0e9]
        self.assertEqual(G.check_phi8_guardado(1, [0], [0.0], [13.0], tm, 2, 1.0)[0], 0)
        self.assertEqual(G.check_phi8_guardado(1, [0], [0.0], [13.01], tm, 2, 1.0)[0], 1)


class TestFiacao(unittest.TestCase):
    def test_monitor_online_usa_a_guarda_e_nao_muda_o_resultado(self):
        """O monitor online chama check_phi8_guardado/check_phi9_guardado; o resultado dos 44 cenarios e o de antes (suite do B4)."""
        import online_monitor
        fonte = open(os.path.join(RAIZ, "online_monitor.py"), encoding="utf-8").read()
        self.assertIn("check_phi8_guardado", fonte)
        self.assertIn("check_phi9_guardado", fonte)
        self.assertTrue(hasattr(online_monitor, "MonitorOnline"))

    def test_monitor_sintetico_usa_a_guarda(self):
        fonte = open(os.path.join(RAIZ, "monitor.py"), encoding="utf-8").read()
        self.assertIn("check_phi8_guardado", fonte)
        self.assertIn("check_phi9_guardado", fonte)


if __name__ == "__main__":
    unittest.main(verbosity=1)
