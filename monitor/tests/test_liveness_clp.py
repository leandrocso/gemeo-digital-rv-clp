# -*- coding: utf-8 -*-
"""Fase 6 -- liveness no modelo do CLP. Confere, SEM ESBMC:
  1. o automato de Buchi (gerado pelo Spot, buchi_spot/buchi_spot.json) contra um AVALIADOR LTL INDEPENDENTE (semantica de G/F/-> em palavras ultimamente periodicas);
  2. o monitor de 4 valores contra a definicao (⊥p sse phi e falsa quando o ultimo estado se repete); liveness pura nunca e definitiva;
  3. as tabelas empacotadas do cabecalho C contra os vetores legiveis; cabecalhos gerados em dia;
  4. o modelo do CLP: so anda pelas arestas de plc_model.py, exercita todas, timers batem com plc_model/receita 13;
  5. a invariancia a stuttering (monitor chamado so nas trocas == monitor chamado a cada scan);
  6. a vivacidade EXATA (espaco de estados inteiro): original ok sob F1, mutantes e original-sem-F1 violam.
"""
import os
import subprocess
import sys
from itertools import product

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)

import liveness_clp as L  # noqa: E402
import plc_model as plc  # noqa: E402

LETRAS = range(L.NUM_LETRAS)


# ---------- avaliador LTL independente: G(ini -> F(fim | alm)) em palavra u . v^omega ----------
def phi_em_lasso(u, v):
    """phi vale em u.v^omega?  Direto da semantica: para toda posicao com ini, existe posicao >= ela com fim ou alm."""
    def resp(l):
        _, fim, alm = L._bits(l)
        return bool(fim or alm)

    def ini(l):
        return bool(L._bits(l)[0])

    palavra_u, palavra_v = list(u), list(v)
    for i, l in enumerate(palavra_u):
        if ini(l) and not (any(resp(x) for x in palavra_u[i:]) or any(resp(x) for x in palavra_v)):
            return False
    for l_i, l in enumerate(palavra_v):
        if ini(l) and not any(resp(x) for x in palavra_v):      # no laco, "de novo" alcanca todo o laco
            return False
    return True


def test_buchi_aceita_exatamente_a_negacao_de_phi():
    """!phi aceita u.v^omega <=> phi falsa em u.v^omega (|u| <= 3, |v| <= 2, as 8 letras): 8^3*8^2 combinacoes, tamanhos 0..3 e 1..2."""
    n = 0
    for nu in range(0, 4):
        for u in product(LETRAS, repeat=nu):
            for nv in (1, 2):
                for v in product(LETRAS, repeat=nv):
                    assert L.aceita_lasso(L.S0, u, v) == (not phi_em_lasso(u, v)), (u, v)
                    n += 1
    assert n > 10000


def test_veredito_4_valores_contra_a_definicao():
    """Para todo prefixo u (nao vazio, ate 5 letras): ⊥p sse phi e falsa em u . ultima^omega; nunca ⊤ nem ⊥ (vivacidade pura)."""
    for nu in range(1, 6):
        for u in product(LETRAS, repeat=nu):
            m = L.MonitorBuchi()
            for l in u:
                m.passo(*L._bits(l))
            esperado = L.B4_OK_PRES if phi_em_lasso(u, [u[-1]]) else L.B4_VIOL_PRES
            assert m.veredito() == esperado, u


def test_vivacidade_pura_nao_tem_veredito_definitivo():
    assert L.TAB["vazio"] == [1, 0, 0, 0]          # so o macroestado vazio (inalcancavel a partir de {q0})
    assert L.TAB["universal"] == [0, 0, 0, 0]
    assert all(L.universal(S)[1] is not None for S in range(L.NUM_MACRO))   # testemunha (contra-exemplo) da nao universalidade em todos
    # alcancaveis a partir de {q0}: {q0} e {q0,q1}; nenhum e definitivo
    S, vistos = L.S0, {L.S0}
    pilha = [L.S0]
    while pilha:
        S = pilha.pop()
        for l in LETRAS:
            n = L.delta(S, l)
            if n not in vistos:
                vistos.add(n)
                pilha.append(n)
    assert vistos == {1, 3}
    assert all(not L.TAB["vazio"][S] and not L.TAB["universal"][S] for S in vistos)


def test_tabelas_empacotadas_do_C_batem_com_os_vetores():
    for S in range(L.NUM_MACRO):
        for l in LETRAS:
            assert (_pack("delta") >> (2 * (S * 8 + l))) & 3 == L.TAB["delta"][S][l]
            assert (_pack("stutter") >> (S * 8 + l)) & 1 == L.TAB["stutter"][S][l]
        assert (_pack("vazio") >> S) & 1 == L.TAB["vazio"][S]
        assert (_pack("universal") >> S) & 1 == L.TAB["universal"][S]


def _pack(nome):
    txt = open(os.path.join(RAIZ, "c", "buchi_tabelas.h"), encoding="utf-8").read()
    chave = {"delta": "BUCHI_DELTA_PACK", "stutter": "BUCHI_STUTTER_PACK", "vazio": "BUCHI_VAZIO_PACK", "universal": "BUCHI_UNIVERSAL_PACK"}[nome]
    for ln in txt.splitlines():
        if ln.startswith(f"#define {chave}"):
            return int(ln.split()[2].rstrip("ULul"), 16)
    raise AssertionError(chave)


def test_cabecalhos_gerados_em_dia():
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(RAIZ, "gerar_liveness_clp.py"), "--confere"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr or r.stdout


# ---------- modelo do CLP ----------
def test_grafo_do_modelo_e_o_do_plc_model():
    assert L.ARESTAS_SET == frozenset(plc.ARESTAS_NOMINAIS) | frozenset(plc.ARESTAS_DESVIO)
    assert len(L.ARESTAS) == 33
    # passos 105, 106 e 132 existem no indice (22 passos) mas nunca sao ativados
    assert plc.NUM_PASSOS == 22 and all(L.TIPO[p] == L.NUNCA for p in plc.PASSOS_NUNCA_ATIVADOS)


def test_timers_batem_com_plc_model_e_receita_13():
    assert L.TEMPO[40] == 1 and L.TEMPO[110] == 1 and L.TEMPO[120] == 1 and L.TEMPO[130] == 3 and L.TEMPO[135] == 1   # T#5s,2s,5s,15s,3s / 5 s
    assert L.TEMPO[72] == 2                                                                              # T#10s / 5 s
    assert (L.TEMPO[20], L.TEMPO[30], L.TEMPO[50], L.TEMPO[60], L.TEMPO[80], L.TEMPO[90], L.TEMPO[100]) == (2, 1, 12, 1, 9, 1, 2)   # 10,5,60,3,45,3,6 s
    assert not ({0, 10, 15, 42} & set(L.TEMPO))                                                          # passos sem timer no CLP


def test_modelo_so_anda_por_arestas_e_exercita_todas():
    r = L.explora(None, True)          # scan() tem assert de aresta; se andasse fora do grafo, levantaria AssertionError
    assert r["arestas_vistas"] == L.ARESTAS_SET


def test_alarme_so_muda_junto_com_troca_de_passo():
    est_ini = [(p, t, a) for p in plc.PASSOS if L.TIPO[p] != L.NUNCA for t in range(0, 4) for a in (0, 1)]
    for est in est_ini:
        for c, f in product((0, 1), repeat=2):
            novo, mudou = L.scan(est, c, f)
            assert mudou or novo[2] == est[2], (est, c, f)


def test_invariancia_a_stuttering():
    """O monitor chamado so nas trocas de passo da o mesmo veredito que chamado a cada scan (phi nao tem X)."""
    for cen in L.CENARIOS:
        for mut in (None, 50):
            assert L.simula(cen, 60, mut, por_scan=False) == L.simula(cen, 60, mut, por_scan=True)


def test_monitor_igual_ao_rastreador_independente_em_todo_alcancavel():
    """O invariante que o ESBMC prova ate k, conferido no espaco de estados inteiro: veredito = ⊥p sse ciclo aberto."""
    ok = True
    from collections import deque
    ini = (L.ESTADO_INICIAL, L.MonitorBuchi(), L.ciclo_aberto_prox(0, L.ESTADO_INICIAL))
    ini[1].passo(*L._bits(L.letra_do_estado(L.ESTADO_INICIAL)))
    vistos, fila = {(ini[0], ini[1].S, ini[1].ultima, ini[2])}, deque([ini])
    while fila:
        est, m, ab = fila.popleft()
        assert (m.veredito() == L.B4_VIOL_PRES) == bool(ab)
        assert bool(m.S & 2) == bool(ab)
        for c, f in L.entradas_f1(est):
            n, mudou = L.scan(est, c, f)
            m2 = L.MonitorBuchi()
            m2.S, m2.ultima = m.S, m.ultima
            if mudou:
                m2.passo(*L._bits(L.letra_do_estado(n)))
            ab2 = L.ciclo_aberto_prox(ab, n)
            chave = (n, m2.S, m2.ultima, ab2)
            if chave not in vistos:
                vistos.add(chave)
                fila.append((n, m2, ab2))
    assert ok


# ---------- vivacidade exata ----------
def test_original_com_F1_nao_tem_ciclo_aberto_infinito():
    r = L.explora(None, True)
    assert r["laco_ciclo_aberto"] is None and r["violacao_limite"] is None
    assert L.menor_k_violacao(None, True) is None


@pytest.mark.parametrize("p", L.PASSOS_COM_TIMEOUT)
def test_cada_mutante_tem_laco_com_ciclo_aberto(p):
    r = L.explora(p, True)
    assert r["laco_ciclo_aberto"] is not None and r["laco_ciclo_aberto"][0][0] == p       # preso no proprio passo
    assert L.menor_k_violacao(p, True) is not None


def test_sem_F1_o_original_fica_preso_em_P42():
    """O CLP nao limita P42: sem a premissa de que a liberacao chega, ha vivacidade violada no ORIGINAL."""
    r = L.explora(None, False)
    assert r["laco_ciclo_aberto"] is not None and r["laco_ciclo_aberto"][0][0] == 42
    assert L.menor_k_violacao(None, False) == 11   # 0-10-15-20(2 scans)-30-40-42: P20 e teste cronometrado (era 10 quando o P20 saia no 1o scan)


def test_oscilacao_no_ciclo_nominal():
    """Ciclo nominal com os testes cronometrados do CLP (o P50 espera os 12 scans = 60 s inteiros): aberto em P20 (scan 3), fecha ao entrar em P110 (scan 29)."""
    v = L.simula("nominal", 40)
    assert v[:3] == [L.B4_OK_PRES] * 3 and v[3] == L.B4_VIOL_PRES and v[28] == L.B4_VIOL_PRES and v[29] == L.B4_OK_PRES
    assert v[36] == L.B4_OK_PRES and v[37] == L.B4_VIOL_PRES                                                          # segundo ciclo abre
    assert set(v) == {L.B4_OK_PRES, L.B4_VIOL_PRES}                                                                   # nunca definitivo


def test_mutante_de_P50_fica_em_bottom_p_persistente():
    """Vacuo fora da faixa no fim do teste do P50: o original alarma (falha e volta a ⊤p); o mutante (sem a saida de falha) fica preso."""
    v = L.simula("sem_condicao_50", 60, sem_timeout=50)
    assert all(x == L.B4_VIOL_PRES for x in v[3:])                    # ciclo aberto em P20 (scan 3) e nunca fecha
    o = L.simula("sem_condicao_50", 60)
    assert o[19] == L.B4_VIOL_PRES and o[20] == L.B4_OK_PRES and L.B4_OK_PRES in o[40:]


def test_classes_dos_passos_como_no_programa_do_clp():
    """Classes lidas no codigo C traduzido (docs/confronto_programa_pdf_monitor.md)."""
    assert L.PASSOS_COM_TIMEOUT == (20, 30, 40, 50, 60, 70, 80, 85, 90)          # os 9 candidatos a mutante
    assert {p for p in L.TIPO if L.TIPO[p] == L.TESTE} == {20, 30, 40, 50, 60, 70, 85, 90}
    assert {p for p in L.TIPO if L.TIPO[p] == L.COND} == {80}
    assert {p for p in L.TIPO if L.TIPO[p] == L.FIXO} == {72, 100, 110, 130, 135}
    assert L.TIPO[120] == L.OPER


def test_p120_espera_a_confirmacao_do_operador():
    """P120: depois do timer espera o BIC1 (cond_ok); sem confirmacao fica la sem alarme e sem prazo."""
    est = (120, 5, 0)
    assert L.scan(est, cond_ok=0, falha=0)[0] == (120, 6, 0)
    assert L.scan(est, cond_ok=1, falha=0)[0] == (130, 0, 0)


def test_teste_cronometrado_so_decide_no_fim_do_timer():
    """P60 (T = 1) segue com a faixa OK e falha com a faixa fora; P50 (T = 12) ignora a faixa antes do fim do timer."""
    assert L.scan((60, 0, 0), cond_ok=1, falha=0)[0] == (70, 0, 0)
    assert L.scan((60, 0, 0), cond_ok=0, falha=0)[0] == (40, 0, 1)
    assert L.scan((50, 3, 0), cond_ok=0, falha=0)[0] == (50, 4, 0)
    assert L.scan((50, 3, 0), cond_ok=1, falha=0)[0] == (50, 4, 0)
    assert L.scan((50, 3, 0), cond_ok=0, falha=1)[0] == (40, 0, 1)


def test_p72_e_atraso_fixo_sem_alarme():
    """P72 (codigo C traduzido): TON de 10 s que avanca para o 80; so a parada do operador (codigo 43) leva ao 100 (alarme)."""
    assert L.TIPO[72] == L.FIXO and 72 not in L.PASSOS_COM_TIMEOUT
    est = (72, 0, 0)
    assert L.scan(est, cond_ok=0, falha=0)[0] == (72, 1, 0)           # 1o scan: ainda no atraso
    assert L.scan((72, 1, 0), cond_ok=0, falha=0)[0] == (80, 0, 0)    # 2o scan (T = 2): avanca, sem alarme
    assert L.scan(est, cond_ok=0, falha=1)[0] == (100, 0, 1)          # parada do operador: 100 com alarme


# ---------- alfabeto restrito (Morse et al. 2013, secao 5.4) ----------
def test_alfabeto_restrito_nao_muda_as_tabelas():
    """ini e fim nunca valem juntos (P20 x P110) e ini nunca vale com alm (o alarme zera ao entrar em P15/P10): so 5 das 8 letras
    podem ocorrer. Reduzir o alfabeto a elas nao muda universal, vazio nem stutter: o monitor nao deixa de dar ⊥ onde poderia."""
    legais = [l for l in LETRAS if not (l & 1 and l & 2) and not (l & 1 and l & 4)]
    assert legais == [0, 1, 2, 4, 6]
    for S in (1, 3):                     # macroestados alcancaveis a partir de {q0}
        assert any(not L.aceita_lasso(S, u, v) for u in [()] + [(l,) for l in legais] for v in [(l,) for l in legais])   # nao universal
        ar = lambda q: sorted({d for l in legais for d in L.delta_estado(q, l)})
        vazio = not any(a in L._alcanca(S, ar) and L._em_ciclo(a, ar) for a in L.ACEITADORES)
        assert vazio == bool(L.TAB["vazio"][S]) is False
        for l in legais:
            assert L.TAB["stutter"][S][l] == L.stutter_aceita(S, l)


def test_p80_vazao_parou_com_faixa_fora_segue_ao_85_com_alarme():
    """Visto na conformidade (rodada de 12/11): vazao parada com a faixa baixa = falha 80, mas o programa segue ao 85 (nao aborta)."""
    est = (80, 0, 0)
    assert L.scan(est, cond_ok=1, falha=1)[0] == (85, 0, 1)           # 85 com alarme
    assert L.scan(est, cond_ok=1, falha=0)[0] == (85, 0, 0)           # faixa OK: 85 sem alarme
    assert L.scan(est, cond_ok=0, falha=1)[0] == (100, 0, 1)          # parada do operador com a vazao correndo: 100
