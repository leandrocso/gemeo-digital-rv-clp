# -*- coding: utf-8 -*-
"""Testes do catalogo de propriedades (Fase 1): `propriedades.py`.

    python tests/test_catalogo.py            (ou: python -m pytest tests/test_catalogo.py)

Conferem: (1) o catalogo e coerente; (2) os nomes batem com o README, com o codigo C e com o Python;
(3) os nomes que o monitor realmente emite estao no catalogo; (4) as proposicoes at(p) sao mutuamente
exclusivas (fases do monitor lote/sintetico e passos do CLP); (5) docs/tabela_propriedades.md esta em dia.
"""
import os
import re
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import gerar_tabela_propriedades as G  # noqa: E402
import monitor_core as core            # noqa: E402
import plc_model                       # noqa: E402
import propriedades as P               # noqa: E402
from automaton import Phase            # noqa: E402


def le(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class TestCatalogo(unittest.TestCase):
    def test_catalogo_valido_e_completo(self):
        self.assertEqual(P.valida_catalogo(), [])
        self.assertEqual([e["nome_artigo"] for e in P.PROPRIEDADES],
                         ["φ1", "φ2", "φ3", "φ4", "φ5", "φ6", "φ7", "φ8", "φ9", "φ10", "φ10S"])

    def test_prazos_sao_resposta_com_prazo_e_valor_e_safety(self):
        self.assertEqual(P.por_nome_artigo("φ8")["classe"], "resposta_com_prazo")
        self.assertEqual(P.por_nome_artigo("φ9")["classe"], "resposta_com_prazo")
        self.assertEqual(P.por_nome_artigo("φ7")["classe"], "safety")
        self.assertEqual(P.por_nome_artigo("φ10S")["classe"], "sequencia")

    def test_rotulos(self):
        self.assertEqual(P.rotulo("phi1", "lote", unicode_ok=True), "phi1 (φ5)")
        self.assertEqual(P.rotulo("phi5", "lote", unicode_ok=False), "phi5 (phi9)")
        self.assertEqual(P.rotulo("phi6", "online", unicode_ok=True), "phi6 (φ10)")
        self.assertEqual(P.rotulo("phi6", "sintetico", unicode_ok=True), "phi6 (φ10S)")
        self.assertEqual(P.rotulo("phi6", None, unicode_ok=True), "phi6 (φ10/φ10S)")
        self.assertEqual(P.rotulo("nome_desconhecido"), "nome_desconhecido")


class TestNomesEImplementacao(unittest.TestCase):
    def test_funcoes_existem_em_python_e_em_c(self):
        c = le("c", "monitor_core.c")
        h = le("c", "monitor_core.h")
        for e in P.PROPRIEDADES:
            py = e["funcao_py"].split(".")[-1]
            self.assertTrue(hasattr(core, py), f"{e['nome_artigo']}: {py} nao existe em monitor_core.py")
            self.assertRegex(c, r"CheckResult\s+%s\s*\(" % e["funcao_c"], f"{e['nome_artigo']}: {e['funcao_c']} nao definida em monitor_core.c")
            self.assertIn(e["funcao_c"], h, f"{e['funcao_c']} nao declarada em monitor_core.h")

    def test_bate_com_a_tabela_do_readme(self):
        linhas = re.findall(r"^\| (φ\d+S?) \|[^|]*\|\s*`([^`]+)`[^|]*\|\s*`([^`]+)`\s*\|", le("README.md"), re.M)
        self.assertEqual(len(linhas), len(P.PROPRIEDADES), "README e catalogo tem numero diferente de condicoes")
        for art, cod, func in linhas:
            e = P.por_nome_artigo(art)
            self.assertEqual((cod, func), (e["nome_codigo"], e["funcao_py"].split(".")[-1]), f"{art}: README difere do catalogo")

    def test_nomes_emitidos_pelo_monitor_sintetico_estao_no_catalogo(self):
        import scenarios
        from config import load_circuit_config
        from monitor import run_monitor
        conhecidos = {e["nome_codigo"] for e in P.PROPRIEDADES if "sintetico" in e["avaliada_em"]}
        emitidos = set()
        for circ in scenarios.CIRCUITOS:
            cfg = load_circuit_config(circ)
            for _nome, gera, _esperado in scenarios.cenarios_do_circuito(circ):
                emitidos |= {r.prop_id for r in run_monitor(gera(), cfg)}
        self.assertEqual(emitidos - conhecidos, set(), "o monitor emite nomes ausentes do catalogo")
        self.assertEqual(conhecidos - emitidos, set(), "o catalogo lista nomes que o monitor sintetico nao emite")

    def test_nomes_do_monitor_online_estao_no_catalogo(self):
        import online_monitor as om
        conhecidos = {e["nome_codigo"] for e in P.PROPRIEDADES if "online" in e["avaliada_em"]}
        usados = set(om._PROP_JANELA.values()) | set(om._PROP_PERDA.values()) | {"phi4", "phi5", "phi6"}
        self.assertEqual(usados, conhecidos)


class TestExclusaoMutua(unittest.TestCase):
    """at(p) e at(q) nunca valem juntas (p != q): o estado do registro e UM inteiro. O que pode falhar na pratica
    e a CODIFICACAO (dois nomes com o mesmo numero; indice do C diferente do Python), por isso e isso que se confere."""

    @staticmethod
    def _exclusivas(valores):
        for s in valores:                       # em cada registro, exatamente um at(p) e verdadeiro
            vivas = [p for p in valores if s == p]
            if len(vivas) != 1:
                return False
        return True

    def test_exclusao_mutua_phase(self):
        valores = [int(p) for p in Phase]
        self.assertEqual(len(Phase.__members__), len(set(valores)), "Phase tem nomes repetidos (sinonimos de IntEnum)")
        self.assertEqual(sorted(valores), list(range(len(valores))), "indices de Phase nao sao 0..n-1")
        h = le("c", "monitor_core.h")
        self.assertEqual(int(re.search(r"#define NUM_PHASES\s+(\d+)", h).group(1)), len(valores))
        for nome, idx in re.findall(r"#define IDX_(\w+)\s+(\d+)", h):
            self.assertEqual(int(Phase[nome]), int(idx), f"IDX_{nome} do C difere de Phase.{nome}")
        self.assertTrue(self._exclusivas(valores))

    def test_exclusao_mutua_passos_clp(self):
        passos = list(plc_model.PASSOS)
        self.assertEqual(len(passos), len(set(passos)), "PASSOS tem passo repetido")
        self.assertEqual(plc_model.NUM_PASSOS, len(passos))
        self.assertEqual(sorted(plc_model.IDX.values()), list(range(len(passos))), "IDX nao e bijetivo")
        self.assertTrue(self._exclusivas(passos))


class TestTabelaDoc(unittest.TestCase):
    def test_tabela_gerada_esta_em_dia(self):
        self.assertEqual(le("docs", "tabela_propriedades.md"), G.gera(),
                         "docs/tabela_propriedades.md desatualizado: python gerar_tabela_propriedades.py")


if __name__ == "__main__":
    unittest.main(verbosity=2)
