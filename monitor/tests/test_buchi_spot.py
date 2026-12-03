# -*- coding: utf-8 -*-
"""Item (ii) do retorno do professor: o automato de Buchi e as tabelas do monitor vem do SPOT (buchi_spot/buchi_spot.json).
Confere, SEM o Spot instalado, que o arquivo gerado e coerente e que nada se perdeu na passagem para o monitor:
  1. o arquivo foi gerado pelo Spot, com todas as provas de equivalencia aprovadas e o hash do HOA conferindo;
  2. os sucessores por letra gravados sao os do HOA (lidos aqui por um LEITOR DE HOA INDEPENDENTE do exportador);
  3. as tabelas do Spot == as recalculadas em Python a partir do mesmo automato (delta, stutter, vazio) e, para `universal`,
     cada 0 tem uma palavra testemunha nao aceita;
  4. o automato do Spot aceita as mesmas palavras u.v^omega que o automato feito a mao da v31 (ORACULO) -- |u| <= 3, |v| <= 2;
  5. c/buchi_tabelas.h cita o hash do HOA do Spot.
"""
import hashlib
import os
import re
import sys
from itertools import product

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

import liveness_clp as L  # noqa: E402

SP = L.SPOT
LETRAS = range(L.NUM_LETRAS)


def test_gerado_pelo_spot_com_todas_as_provas():
    assert "spot" in SP["versoes"]["ltl2tgba"].lower()
    assert SP["provas"] and all(SP["provas"].values())
    for chave in ("a_negacao_do_texto_igual_a_negacao_sintatica", "b_spot_igual_a_formula_negphi",
                  "c_spot_igual_ao_automato_manual_v31", "d_spot_inter_phi_vazio"):
        assert SP["provas"][chave] is True, chave
    assert hashlib.sha256(SP["hoa"].encode("utf-8")).hexdigest() == SP["hoa_sha256"]
    arq = os.path.join(RAIZ, "buchi_spot", "negphi_spot.hoa")
    assert open(arq, encoding="utf-8", newline="").read() == SP["hoa"]


# ---------- leitor de HOA independente (so o necessario: rotulos de aresta com t, f, !, &, |, parenteses) ----------
def _le_hoa(txt):
    aps = re.search(r'^AP: \d+ (.*)$', txt, re.M).group(1)
    aps = re.findall(r'"([^"]+)"', aps)
    ini = int(re.search(r'^Start: (\d+)$', txt, re.M).group(1))
    corpo = txt.split("--BODY--")[1].split("--END--")[0]
    estados, aceit, atual = {}, set(), None
    for ln in corpo.strip().splitlines():
        m = re.match(r'State: (\d+)(?: "[^"]*")?(?: \{(\d+)\})?', ln)
        if m:
            atual = int(m.group(1))
            estados[atual] = []
            if m.group(2) is not None:
                aceit.add(atual)
            continue
        m = re.match(r'\[(.*)\] (\d+)$', ln.strip())
        assert m, ln
        estados[atual].append((m.group(1), int(m.group(2))))
    return aps, ini, aceit, estados


def _avalia(rotulo, valor_ap):
    toks = re.findall(r't|f|\d+|[!&|()]', rotulo.replace(" ", ""))
    assert "".join(toks) == rotulo.replace(" ", ""), rotulo
    py = {"t": "True", "f": "False", "!": " not ", "&": " and ", "|": " or ", "(": "(", ")": ")"}
    expr = "".join(py[t] if t in py else f"v[{int(t)}]" for t in toks)
    return eval(expr, {"__builtins__": {}}, {"v": valor_ap})      # tokens validados acima: so constantes, v[i] e operadores


def test_sucessores_gravados_sao_os_do_hoa():
    aps, ini, aceit, estados = _le_hoa(SP["hoa"])
    assert sorted(aps) == ["alm", "fim", "ini"]
    assert ini == SP["inicial"] and sorted(aceit) == SP["aceitadores"] and len(estados) == SP["num_estados"]
    for q, arestas in estados.items():
        for l in LETRAS:
            i, f, a = L._bits(l)
            v = [{"ini": i, "fim": f, "alm": a}[nome] for nome in aps]   # casa as proposicoes pelo nome
            esperado = sorted({d for rot, d in arestas if _avalia(rot, v)})
            assert list(SP["sucessores"][q][l]) == esperado, (q, l)


def test_tabelas_do_spot_batem_com_o_recalculo():
    R = L.tabelas_recalculadas()
    for k in ("delta", "stutter", "vazio"):
        assert L.TAB[k] == R[k], k
    for S in range(L.NUM_MACRO):
        if L.TAB["universal"][S] == 0:
            assert R["contra_exemplos"][S] is not None, S          # o Spot diz "nao universal": existe palavra nao aceita
        else:
            assert R["universal"][S] == 1, S                       # o Spot diz "universal": a busca nao pode achar contra-exemplo


def _aceita_manual(u, v):
    """Aceitacao de u.v^omega pelo automato a mao da v31 (o mesmo algoritmo de L.aceita_lasso, sobre TRANSICOES_MANUAL_V31)."""
    from collections import deque

    def suc_q(q, l):
        return [d for o, g, d in L.TRANSICOES_MANUAL_V31 if o == q and g(*L._bits(l))]
    S = {0}
    for l in u:
        S = {d for q in S for d in suc_q(q, l)}
    n = len(v)
    vistos, fila = {(q, 0) for q in S}, deque((q, 0) for q in S)

    def suc(no):
        q, i = no
        return [(d, (i + 1) % n) for d in suc_q(q, v[i])]
    while fila:
        x = fila.popleft()
        for y in suc(x):
            if y not in vistos:
                vistos.add(y)
                fila.append(y)
    for x in vistos:
        if x[0] == 1:
            alc, f2 = set(), deque(suc(x))
            while f2:
                y = f2.popleft()
                if y not in alc:
                    alc.add(y)
                    f2.extend(suc(y))
            if x in alc:
                return True
    return False


def test_spot_e_automato_manual_aceitam_as_mesmas_palavras():
    n = 0
    for nu in range(0, 4):
        for u in product(LETRAS, repeat=nu):
            for nv in (1, 2):
                for v in product(LETRAS, repeat=nv):
                    assert L.aceita_lasso(L.S0, u, v) == _aceita_manual(u, v), (u, v)
                    n += 1
    assert n > 10000


def test_cabecalho_c_cita_o_spot():
    h = open(os.path.join(RAIZ, "c", "buchi_tabelas.h"), encoding="utf-8").read()
    assert SP["hoa_sha256"] in h and "GERADO PELO SPOT" in h
