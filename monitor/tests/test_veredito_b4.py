# -*- coding: utf-8 -*-
"""Testes do veredito de 4 valores (B4), Fase 2: `veredito.py` (espelho de c/veredito_b4.c).

    python tests/test_veredito_b4.py        (ou: python -m pytest tests/test_veredito_b4.py)

Conferem: (1) as regras por classe; (2) irrevogabilidade (um passo, cadeias e sobre prefixos de traco);
(3) compatibilidade com as funcoes antigas: no fim do ciclo (done) o veredito e OK_DEF ou VIOL_DEF e
VIOL_DEF <=> violacao do check antigo; (4) o monitor online sobre o simulador (44 cenarios, 2 circuitos);
(5) o lote (dado real); (6) classes do catalogo e amostra do diferencial Python x C em dia.
"""
import os
import random
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "c"))

import gerar_amostra_b4 as G   # noqa: E402
import monitor_core as core    # noqa: E402
import veredito as V           # noqa: E402
from veredito import Veredito as B  # noqa: E402

TODOS = list(B)
NAO_DEF = [B.OK_PRES, B.VIOL_PRES]


class TestRegras(unittest.TestCase):
    def test_safety(self):
        self.assertEqual(V.b4_safety(True, False), B.VIOL_DEF)
        self.assertEqual(V.b4_safety(True, True), B.VIOL_DEF)
        self.assertEqual(V.b4_safety(False, False), B.OK_PRES)       # ciclo em andamento
        self.assertEqual(V.b4_safety(False, True), B.OK_DEF)         # (invariante) U done

    def test_guarded_safety(self):
        self.assertEqual(V.b4_guarded(True, True, False), B.VIOL_DEF)
        self.assertEqual(V.b4_guarded(False, True, False), B.OK_PRES)
        self.assertEqual(V.b4_guarded(False, False, False, B.OK_PRES), B.OK_PRES)     # guarda falsa: mantem o anterior
        self.assertEqual(V.b4_guarded(False, False, False, B.VIOL_PRES), B.VIOL_PRES)
        self.assertEqual(V.b4_guarded(False, False, True, B.VIOL_PRES), B.OK_DEF)     # done vence a guarda

    def test_resposta_com_prazo(self):
        self.assertEqual(V.b4_resposta(True, False, False), B.VIOL_DEF)               # prazo estourado
        self.assertEqual(V.b4_resposta(False, True, False), B.VIOL_PRES)              # aguardando, por stuttering estouraria
        self.assertEqual(V.b4_resposta(False, False, False), B.OK_PRES)               # nada devido
        self.assertEqual(V.b4_resposta(False, True, True), B.OK_DEF)

    def test_ordem_e_conjuncao(self):
        self.assertLess(B.VIOL_DEF, B.VIOL_PRES)
        self.assertLess(B.VIOL_PRES, B.OK_PRES)
        self.assertLess(B.OK_PRES, B.OK_DEF)
        self.assertEqual(V.conjuncao(B.OK_DEF, B.OK_PRES, B.VIOL_PRES), B.VIOL_PRES)
        self.assertEqual(V.conjuncao(B.OK_DEF, B.VIOL_DEF, B.OK_PRES), B.VIOL_DEF)
        self.assertEqual(V.conjuncao(), B.OK_DEF)
        self.assertEqual([b.simbolo for b in B], ["⊥", "⊥p", "⊤p", "⊤"])

    def test_classes_do_catalogo_regem_os_combinadores(self):
        esperado = {"janela_P20": "guarded_safety", "perda_P30": "guarded_safety", "phi3": "guarded_safety",
                    "perda_P60": "guarded_safety", "phi1": "guarded_safety", "janela_P90": "guarded_safety",
                    "phi2": "safety", "phi4": "resposta_com_prazo", "phi5": "resposta_com_prazo"}
        for prop, classe in esperado.items():
            self.assertEqual(V.classe_b4(prop), classe, prop)
        self.assertEqual(V.classe_b4("phi6", "online"), "guarded_safety")
        self.assertEqual(V.classe_b4("janela_P70"), "guarded_safety")      # janela generica fora do catalogo


class TestIrrevogabilidade(unittest.TestCase):
    def test_definitivo_nunca_muda(self):
        for tipo in range(3):
            for ant in (B.VIOL_DEF, B.OK_DEF):
                for violado in (0, 1):
                    for flag in (0, 1):
                        for done in (0, 1):
                            f = [lambda: V.b4_safety(violado, done, ant), lambda: V.b4_guarded(violado, flag, done, ant),
                                 lambda: V.b4_resposta(violado, flag, done, ant)][tipo]
                            self.assertEqual(f(), ant)

    def test_cadeias_aleatorias(self):
        rng = random.Random(7)
        for _ in range(2000):
            tipo = rng.randrange(3)
            v = B.OK_PRES
            vistos = []
            for _p in range(6):
                viol, flag, done = rng.randint(0, 1), rng.randint(0, 1), rng.randint(0, 1)
                v = [V.b4_safety(viol, done, v), V.b4_guarded(viol, flag, done, v), V.b4_resposta(viol, flag, done, v)][tipo]
                vistos.append(v)
            for i, x in enumerate(vistos):
                if x.definitivo:
                    self.assertTrue(all(y == x for y in vistos[i:]), vistos)

    def test_violacao_definitiva_sobrevive_a_extensao_do_prefixo(self):
        """janela e phi10: se o prefixo ja e VIOL_DEF, qualquer prefixo maior continua VIOL_DEF."""
        rng = random.Random(11)
        casos = [c for c in G.casos_traco(rng) if c["kind"] in (1, 6)] + [c for c in G.casos_traco(random.Random(12)) if c["kind"] in (1, 6)]
        achou = 0
        for c in casos:
            ant = B.OK_PRES
            marcou = None
            for k in range(c["n"] + 1):
                if c["kind"] == 1:
                    v = V.b4_janela(k, c["states"], c["valor"], c["idx"], c["a"], c["b"], False, ant)
                else:
                    v = V.b4_phi10(k, c["states"], c["ef"], c["et"], c["ne"], c["inicial"], False, ant)
                if marcou is not None:
                    self.assertEqual(v, B.VIOL_DEF, f"VIOL_DEF no prefixo {marcou} sumiu no prefixo {k}")
                if v == B.VIOL_DEF and marcou is None:
                    marcou = k
                    achou += 1
        self.assertGreater(achou, 10)          # o teste exercitou violacoes de verdade


def _violado_antigo(c):
    k, n, st = c["kind"], c["n"], c["states"]
    if k == 1:
        return core.check_janela_na_fase(n, st, c["valor"], c["idx"], c["a"], c["b"])
    if k == 2:
        return core.check_perda_maxima(n, st, c["valor"], c["idx"], c["a"])
    if k == 3:
        return core.check_falha_nao_reportada(c["idx"], c["fim"])
    if k == 4:
        return core.check_phi4_duracao_fases(n, st, c["t_in"], c["t_out"], c["tmax"], c["num_estados"])
    if k == 5:
        return core.check_phi5_duracao_ciclo(n, st, c["t_in"], c["t_out"], c["idx"], c["fim"], c["a"])
    return core.check_transicoes_validas(n, st, c["ef"], c["et"], c["ne"], c["inicial"])


def _b4(c, done, ant):
    k, n, st = c["kind"], c["n"], c["states"]
    if k == 1:
        return V.b4_janela(n, st, c["valor"], c["idx"], c["a"], c["b"], done, ant)
    if k == 2:
        return V.b4_perda(n, st, c["valor"], c["idx"], c["a"], done, ant)
    if k == 3:
        return V.b4_phi7(c["idx"], c["fim"], done, ant)
    if k == 4:
        return V.b4_phi8(n, st, c["t_in"], c["t_out"], c["tmax"], c["num_estados"], c["aberto"], done, ant)
    if k == 5:
        return V.b4_phi9(n, st, c["t_in"], c["t_out"], c["idx"], c["fim"], c["a"], done, ant)
    return V.b4_phi10(n, st, c["ef"], c["et"], c["ne"], c["inicial"], done, ant)


class TestCompatibilidadeComAsFuncoesAntigas(unittest.TestCase):
    def test_fim_de_ciclo_e_conclusivo_e_equivale_ao_check_antigo(self):
        n = 0
        for semente in (1, 2, 3):
            for c in G.casos_traco(random.Random(semente)):
                viol = _violado_antigo(c)[0]
                for ant in NAO_DEF:
                    v = _b4(c, True, ant)
                    self.assertIn(v, (B.OK_DEF, B.VIOL_DEF), c["kind"])
                    self.assertEqual(v == B.VIOL_DEF, viol == 1, f"kind {c['kind']}: done=1 difere do check antigo")
                    n += 1
        self.assertGreater(n, 1000)

    def test_ciclo_em_andamento(self):
        for semente in (4, 5, 6):
            for c in G.casos_traco(random.Random(semente)):
                r = _violado_antigo(c)
                v = _b4(c, False, B.OK_PRES)
                if v == B.VIOL_DEF:
                    self.assertEqual(r[0], 1)                     # VIOL_DEF so se o check antigo acusou
                if r[0] == 1 and c["kind"] != 5:
                    self.assertEqual(v, B.VIOL_DEF)
                if c["kind"] == 5 and r[0] == 1 and r[1] == -1 and r[2] <= r[3]:
                    self.assertEqual(v, B.VIOL_PRES)               # ciclo sem fim dentro do prazo: resposta pendente
                if c["kind"] == 5 and r[0] == 0 and r[1] >= 0:
                    self.assertEqual(v, B.OK_DEF)                  # fim ocorreu no prazo

    def test_funcoes_antigas_nao_foram_alteradas(self):
        import hashlib
        import json
        with open(os.path.join(RAIZ, "baseline", "confusao_v19.json"), encoding="utf-8") as f:
            base = json.load(f)["codigo_sha256"]
        for arq in ("monitor_core.py", "c/monitor_core.c", "c/monitor_core.h"):
            with open(os.path.join(RAIZ, *arq.split("/")), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), base[arq], f"{arq} mudou")


class TestOnlineSimulador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import linha_do_tempo_b4 as L
        cls.L = L
        cls.res = L.resumo()

    def test_todos_os_cenarios_batem_com_o_monitor_online(self):
        ruins = [(x["circuito"], x["nome"], x["kw"]) for x in self.res if not x["compat"]]
        self.assertEqual(ruins, [])
        self.assertEqual(len(self.res), 44)

    def test_irrevogavel_ao_longo_da_linha_do_tempo(self):
        for x in self.res:
            ultimo = {}
            for ln in x["linhas"]:
                for p, v in ln.items():
                    if p in ("t", "evento", "ciclo"):
                        continue
                    if p in ultimo and ultimo[p].definitivo:
                        self.assertEqual(v, ultimo[p], f"{x['nome']}: {p} mudou depois de definitivo")
                    ultimo[p] = v

    def test_fim_conclusivo_so_com_done(self):
        for x in self.res:
            if x["done"]:
                self.assertTrue(all(v.definitivo for v in x["final"].values()), x["nome"])
            if x["classe"] == "interrupcao_operador":
                self.assertFalse(x["done"])
        interrompidos = [x for x in self.res if x["classe"] == "interrupcao_operador"]
        self.assertTrue(interrompidos)
        self.assertTrue(all(x["ciclo"] in (B.OK_PRES, B.VIOL_PRES, B.VIOL_DEF) for x in interrompidos))

    def test_nominal_termina_em_ok_def_e_falha_termina_em_viol_def(self):
        for x in self.res:
            if x["nome"] == "nominal":
                self.assertEqual(x["ciclo"], B.OK_DEF)
            if x["nome"] in ("falha_limite", "travado", "lento", "transicao_ilegal"):
                self.assertEqual(x["ciclo"], B.VIOL_DEF)


class TestLote(unittest.TestCase):
    def test_ciclo_completo_sem_violacao_e_ok_def(self):
        res = {"janela_P20": (False, ""), "phi3": (False, ""), "phi2": (False, ""), "phi5": (False, ""),
               "phi4": (None, "N/A"), "phi6": (None, "N/A")}
        v, por = V.veredito_ciclo_lote(res, done=True)
        self.assertEqual(v, B.OK_DEF)
        self.assertEqual(set(por), {"janela_P20", "phi3", "phi2", "phi5"})      # N/A nao entra

    def test_ciclo_completo_com_violacao_e_viol_def(self):
        res = {"phi1": (True, ""), "phi5": (False, "")}
        v, por = V.veredito_ciclo_lote(res, done=True)
        self.assertEqual((v, por["phi1"], por["phi5"]), (B.VIOL_DEF, B.VIOL_DEF, B.OK_DEF))

    def test_ciclo_interrompido_termina_em_presumivel(self):
        sem = {"phi1": (False, ""), "phi5": (False, "")}
        v, por = V.veredito_ciclo_lote(sem, done=False)
        self.assertEqual((por["phi1"], por["phi5"], v), (B.OK_PRES, B.VIOL_PRES, B.VIOL_PRES))   # phi9: o fim nao ocorreu
        com = {"phi1": (True, ""), "phi5": (False, "")}
        self.assertEqual(V.veredito_ciclo_lote(com, done=False)[0], B.VIOL_DEF)

    def test_equivalencia_com_o_veredito_antigo_no_lote(self):
        rng = random.Random(3)
        for _ in range(500):
            res = {p: (rng.choice([True, False, None]), "") for p in ("janela_P20", "perda_P30", "phi2", "phi5", "phi4")}
            v, _ = V.veredito_ciclo_lote(res, done=True)
            antigo = any(x is True for x, _d in res.values())
            self.assertEqual(v == B.VIOL_DEF, antigo)
            self.assertIn(v, (B.OK_DEF, B.VIOL_DEF))


class TestAmostraDiferencial(unittest.TestCase):
    def test_amostra_b4_h_em_dia(self):
        with open(os.path.join(RAIZ, "c", "amostra_b4.h"), encoding="utf-8") as f:
            self.assertEqual(f.read(), G.gera(), "rode: python c/gerar_amostra_b4.py")

    def test_amostra_cobre_os_quatro_vereditos(self):
        casos = G.casos_traco(random.Random(G.SEMENTE))
        for kind in (1, 2, 4, 5, 6):
            self.assertEqual({c["esperado"] for c in casos if c["kind"] == kind}, {0, 1, 2, 3}, kind)


if __name__ == "__main__":
    unittest.main(verbosity=2)
