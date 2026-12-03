# -*- coding: utf-8 -*-
"""liveness_clp.py -- Fase 6: LIVENESS no MODELO DO CLP (espelho em Python do que o ESBMC verifica em C).

Propriedade (vivacidade pura, sem prazo):      phi_L = G( INICIO -> F( FIM  v  ALARME ) )
    INICIO = o CLP entra em P20 (comeco do trecho automatico),  FIM = entra em P110 (grava dados),
    ALARME = falha de processo levantada (timeout, limite violado, parada do operador).
Em palavras: todo ciclo iniciado termina ou alarma. Ver a diferenca para phi9 (que tem prazo): aqui nao ha numero de
segundos, so "um dia acontece".

Este modulo tem 4 partes (todas independentes do nucleo monitor_core, que continua intocado):
  1. MODELO DO CLP: o grafo de 22 passos (plc_model.py), timers em "scans" e entradas nao deterministicas.
  2. AUTOMATO DE BUCHI da NEGACAO e as TABELAS PRE-CALCULADAS (delta, stutter-accept, bad-prefix, good-prefix), GERADOS PELO
     SPOT (buchi_spot/gera_buchi_spot.py -> buchi_spot/buchi_spot.json, com as provas de equivalencia e as versoes). Ate a v31
     o automato era feito a mao e a universalidade saia de busca por forca bruta; o automato a mao ficou so como ORACULO
     dos testes (TRANSICOES_MANUAL_V31, tests/test_buchi_spot.py).
  3. MONITOR sequencial (um monitor_passo() por troca de passo, sem threads) e o veredito de 4 valores.
  4. EXPLORACAO EXATA do espaco de estados (o modelo e finito): confere sem limite de k o que o ESBMC prova ate k.

Cada funcao tem um espelho em C: c/modelo_clp.c (scan_clp), c/monitor_buchi.c (monitor_passo / monitor_veredito),
c/clp_grafo.h e c/buchi_tabelas.h (GERADOS por gerar_liveness_clp.py a partir deste modulo e de buchi_spot/buchi_spot.json).
"""
from __future__ import annotations

import json
import math
import os
from collections import deque
from itertools import product

import plc_model as plc

AQUI = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------------------------------------------------------ #
# 1. MODELO DO CLP                                                                                                   #
# ------------------------------------------------------------------------------------------------------------------ #
QUANTUM_S = 5.0      # 1 scan do modelo = 5 s de tempo real (DECISAO NOSSA: abstracao de tempo; nao e o ciclo de scan do CLP)
W_P42 = 3            # premissa de ambiente F1: a liberacao do vacuo chega em ate W scans (o CLP nao tem timeout em P42)
TCAP = 255           # o contador de scans no passo satura aqui (nao muda nada ate k = 255)

SEM_TIMER, FIXO, TESTE, COND, NUNCA, OPER = 0, 1, 2, 3, 4, 5
NOME_TIPO = {SEM_TIMER: "espera sem timer", FIXO: "timer fixo", TESTE: "teste cronometrado",
             COND: "condicao com timeout", NUNCA: "nunca ativado", OPER: "timer e confirmacao do operador"}
# Classes LIDAS no codigo C traduzido do CLP (docs/confronto_programa_pdf_monitor.md):
#   TESTE (P20 P30 P40 P50 P60 P70 P85 P90): o passo so sai quando o timer termina; ai a faixa decide (dentro: segue; fora: falha e aborto); a parada do
#                                             operador ou uma falha de processo antes disso sai com alarme
#   COND  (P80): segue quando a vazao para (e TEMPO_ABS ou ABS_OFF); vazao parada com a faixa baixa = falha 80 mas segue ao 85; se o timer estoura, falha 83 e aborto
#   FIXO  (P72 P100 P110 P130 P135): atraso fixo que AVANCA, sem alarme; a parada do operador (P72, P100) sai com alarme
#   OPER  (P120): depois do timer espera a confirmacao do operador (BIC1)
#   SEM_TIMER (P0 P10 P15 P42): esperam condicao ou operador, sem timer
TIPO = {0: SEM_TIMER, 10: SEM_TIMER, 15: SEM_TIMER, 42: SEM_TIMER,
        72: FIXO, 100: FIXO, 110: FIXO, 130: FIXO, 135: FIXO,
        20: TESTE, 30: TESTE, 40: TESTE, 50: TESTE, 60: TESTE, 70: TESTE, 85: TESTE, 90: TESTE,
        80: COND, 120: OPER,
        105: NUNCA, 106: NUNCA, 132: NUNCA}
PASSO_INICIO, PASSO_FIM = 20, 110          # INICIO e FIM da propriedade
PASSOS_COM_TIMEOUT = tuple(p for p in plc.PASSOS if TIPO[p] in (TESTE, COND))     # os 9 candidatos a mutante (sem a saida de falha por faixa/tempo)


def _segundos_do_passo(p: int, receita: dict) -> float:
    if p in plc.TIMER_FIXO_S:
        return plc.TIMER_FIXO_S[p]
    if p in plc.TIMEOUT_ESPERA_S:
        return plc.TIMEOUT_ESPERA_S[p]
    if f"P{p}" in receita:
        return float(receita[f"P{p}"])
    return QUANTUM_S          # P70 e P85: desativados na receita 13 -> 1 scan (valor abstrato)


def tempos_scans() -> dict:
    """passo -> T em scans (arredonda para cima; minimo 1). So para passos com timer/timeout."""
    with open(os.path.join(AQUI, "config_receita13.json"), encoding="utf-8") as f:
        receita = json.load(f)["frontal"]["t_nominal_receita_s"]
    return {p: max(1, math.ceil(_segundos_do_passo(p, receita) / QUANTUM_S)) for p in plc.PASSOS if TIPO[p] in (FIXO, TESTE, COND, OPER)}


TEMPO = tempos_scans()
# circuito frontal; (90, 100) esta nas duas listas de plc_model.py (nominal e desvio): conta uma vez, como nominal
ARESTAS = tuple((a, b, 0) for a, b in plc.ARESTAS_NOMINAIS) + tuple((a, b, 1) for a, b in plc.ARESTAS_DESVIO if (a, b) not in plc.ARESTAS_NOMINAIS)
ARESTAS_SET = frozenset((a, b) for a, b, _ in ARESTAS)
ESTADO_INICIAL = (0, 0, 0)       # (passo, scans no passo, alarme): o CLP liga em P0 (inconsistencia)


def limite_t(p: int) -> int:
    """Maior valor de `t` (scans ja gastos no passo) que um passo pode ter DEPOIS de um scan sem violar a pendencia legitima.
    Passos com timer saem no scan em que t chega a T (entao ficam com t <= T-1); P42 sai pela premissa F1 (t <= W)."""
    if p == 42:
        return W_P42
    if p in TEMPO:
        return TEMPO[p] - 1
    return 0              # P0/P10/P15 nao podem existir com o ciclo aberto


def scan(est, cond_ok: int, falha: int, sem_timeout: int | None = None):
    """UM SCAN do CLP: le as entradas e decide o proximo passo. `cond_ok`: a condicao do passo (faixa no fim do timer, vazao parada, liberacao,
    confirmacao do operador); `falha`: botao de parada do operador ou falha de processo. `sem_timeout` = passo cuja SAIDA DE FALHA por faixa/tempo e RETIRADA
    (mutante): fora da faixa (TESTE) ou timer estourado (COND) o passo fica preso. Devolve (novo_estado, mudou)."""
    p, t, alm = est
    tn = t + 1                         # scans neste passo, contando o atual
    novo, a = p, alm
    T = TEMPO.get(p, 0)

    def teste(ok, desv):               # timer e depois a faixa; parada/falha antes sai com alarme
        nonlocal novo, a
        if falha:
            novo, a = desv, 1
        elif tn >= T:
            if cond_ok:
                novo = ok
            elif p != sem_timeout:
                novo, a = desv, 1

    def cond(ok, desv):                # (P80) condicao -> segue; falha ou timer estourado -> desvio com alarme
        nonlocal novo, a
        if falha and cond_ok:          # vazao parou com a faixa fora (falha 80): segue ao 85 COM alarme (visto na conformidade, rodada de 12/11)
            novo, a = ok, 1
        elif falha:
            novo, a = desv, 1
        elif cond_ok:
            novo = ok
        elif tn >= T and p != sem_timeout:
            novo, a = desv, 1

    def fixo(ok, desv):                # atraso fixo que avanca; parada do operador -> desvio com alarme
        nonlocal novo, a
        if falha:
            novo, a = desv, 1
        elif tn >= T:
            novo = ok

    if p == 0:
        if cond_ok:
            novo = 10
        else:
            novo, a = 110, 1
    elif p == 10:
        if cond_ok:
            novo = 15
    elif p == 15:
        if falha:
            novo = 10                  # cancelou no transito (sem alarme)
        elif cond_ok:
            novo = 20
    elif p == 20:
        teste(30, 40)
    elif p == 30:
        teste(40, 40)
    elif p == 40:
        if falha:
            novo, a = 100, 1
        elif a:                        # abortando: espera a pressao cair e vai a 110
            if tn >= T and cond_ok:
                novo = 110
        elif tn >= T:
            if cond_ok:
                novo = 42
            elif p != sem_timeout:
                novo, a = 100, 1
    elif p == 42:                      # SEM timer no CLP: so a liberacao (ou o operador) tira daqui
        if falha:
            novo, a = 100, 1
        elif cond_ok:
            novo = 50
    elif p == 50:
        teste(60, 40)
    elif p == 60:
        teste(70, 40)
    elif p == 70:
        teste(72, 40)
    elif p == 72:                      # atraso fixo (TON de 10 s) que AVANCA para o 80, sem alarme; BPC1 (codigo 43) vai ao 100
        fixo(80, 100)
    elif p == 80:
        cond(85, 100)
    elif p == 85:
        teste(90, 100)
    elif p == 90:
        teste(100, 100)
    elif p == 100:
        fixo(110, 40)
    elif p == 110:
        if tn >= T:
            novo = 120
    elif p == 120:                     # depois do timer espera a confirmacao do operador
        if tn >= T and cond_ok:
            novo = 15 if a else 130
    elif p == 130:
        if tn >= T:
            novo = 135
    elif p == 135:
        if tn >= T:
            novo = 10
    else:
        raise AssertionError(f"passo {p} nao e ativado pelo CLP")
    if novo != p:
        assert (p, novo) in ARESTAS_SET, f"transicao fora do grafo do CLP: {p} -> {novo}"
        if novo in (10, 15):
            a = 0                      # novo ciclo: o alarme volta a zero
        return (novo, 0, a), True
    return (p, min(tn, TCAP), a), False


def entradas_f1(est):
    """Entradas permitidas pelo ambiente nesse estado (premissa F1 em P42): (cond_ok, falha) in {0,1}^2."""
    p, t, _ = est
    for c, f in product((0, 1), repeat=2):
        if p == 42 and t >= W_P42 and not (c or f):
            continue
        yield c, f


# ------------------------------------------------------------------------------------------------------------------ #
# 2. AUTOMATO DE BUCHI DA NEGACAO + TABELAS                                                                          #
# ------------------------------------------------------------------------------------------------------------------ #
FORMULA = "G( ini -> F( fim | alm ) )"
FORMULA_NEG = "F( ini & G( !fim & !alm ) )"      # = !phi_L (reflexivo: F inclui o proprio instante)
NUM_LETRAS = 8                                     # letra = ini | fim<<1 | alm<<2

# Automato e tabelas vem do Spot (arquivo gerado; sem o Spot instalado, este modulo so LE o resultado gravado).
ARQ_SPOT = os.path.join(AQUI, "buchi_spot", "buchi_spot.json")
with open(ARQ_SPOT, encoding="utf-8") as _f:
    SPOT = json.load(_f)
if not all(SPOT["provas"].values()):
    raise RuntimeError(f"{ARQ_SPOT}: alguma prova de equivalencia nao passou -- rode buchi_spot/rodar_spot.sh")
NUM_ESTADOS = SPOT["num_estados"]                  # 2 (q0 = esperando; q1 = ciclo aberto, ACEITADOR)
Q0 = SPOT["inicial"]
ACEITADORES = frozenset(SPOT["aceitadores"])
SUCESSORES = tuple(tuple(tuple(d) for d in por_letra) for por_letra in SPOT["sucessores"])   # [q][letra] -> destinos


def letra(ini: int, fim: int, alm: int) -> int:
    return (1 if ini else 0) | (2 if fim else 0) | (4 if alm else 0)


def _bits(l: int):
    return l & 1, (l >> 1) & 1, (l >> 2) & 1


# ORACULO (so para os testes): o automato feito a mao ate a v31 -- (origem, guarda sobre (ini, fim, alm), destino)
TRANSICOES_MANUAL_V31 = (
    (0, lambda i, f, a: True, 0),
    (0, lambda i, f, a: bool(i) and not f and not a, 1),
    (1, lambda i, f, a: not f and not a, 1),
)
NUM_MACRO = 1 << NUM_ESTADOS                       # macroestado S = subconjunto dos estados do Spot: bit q = estado q
S0 = 1 << Q0                                       # {q0}


def _estados(S: int):
    return [q for q in range(NUM_ESTADOS) if S >> q & 1]


def delta_estado(q: int, l: int):
    return list(SUCESSORES[q][l])


def delta(S: int, l: int) -> int:
    out = 0
    for q in _estados(S):
        for d in delta_estado(q, l):
            out |= 1 << d
    return out


def _alcanca(S: int, arestas) -> set:
    vistos, fila = set(_estados(S)), deque(_estados(S))
    while fila:
        q = fila.popleft()
        for d in arestas(q):
            if d not in vistos:
                vistos.add(d)
                fila.append(d)
    return vistos


def _em_ciclo(q: int, arestas) -> bool:
    """q esta num ciclo (de comprimento >= 1) do grafo `arestas`?"""
    for d in arestas(q):
        if q in _alcanca(1 << d, arestas):
            return True
    return False


def stutter_aceita(S: int, l: int) -> int:
    """S . l^omega e aceita pelo automato de !phi?  (estado aceitador alcancavel e em ciclo usando so a letra l)"""
    ar = lambda q: delta_estado(q, l)
    return int(any(a in _alcanca(S, ar) and _em_ciclo(a, ar) for a in ACEITADORES))


def vazio(S: int) -> int:
    """A linguagem a partir de S e vazia?  (nenhum aceitador alcancavel e em ciclo)  -> phi satisfeita DEFINITIVAMENTE (T)."""
    ar = lambda q: sorted({d for l in range(NUM_LETRAS) for d in delta_estado(q, l)})
    return int(not any(a in _alcanca(S, ar) and _em_ciclo(a, ar) for a in ACEITADORES))


def aceita_lasso(S: int, u, v) -> bool:
    """O automato aceita u . v^omega a partir do macroestado S?  (u, v listas de letras; v nao vazia)"""
    for l in u:
        S = delta(S, l)
    n = len(v)
    nos0 = {(q, 0) for q in _estados(S)}

    def suc(no):
        q, i = no
        return [(d, (i + 1) % n) for d in delta_estado(q, v[i])]

    vistos, fila = set(nos0), deque(nos0)
    while fila:
        x = fila.popleft()
        for y in suc(x):
            if y not in vistos:
                vistos.add(y)
                fila.append(y)
    for x in vistos:
        if x[0] in ACEITADORES:
            alc, f2 = set(), deque(suc(x))
            while f2:
                y = f2.popleft()
                if y in alc:
                    continue
                alc.add(y)
                f2.extend(suc(y))
            if x in alc:
                return True
    return False


def universal(S: int):
    """CONFERENCIA (testes) da tabela `universal` do Spot, que e exata (complemento vazio). Procura uma palavra NAO aceita a partir de S.
    Devolve (0, contra-exemplo (u, v)) se achou, ou (1, None) se nao achou ate |u|,|v| <= 2. Um contra-exemplo e TESTEMUNHA de que
    S nao e universal; a ausencia nao seria prova -- por isso o valor usado pelo monitor e o do Spot."""
    letras = range(NUM_LETRAS)
    for nu in range(0, 3):
        for u in product(letras, repeat=nu):
            for nv in range(1, 3):
                for v in product(letras, repeat=nv):
                    if not aceita_lasso(S, u, v):
                        return 0, (list(u), list(v))
    return 1, None


def tabelas_recalculadas():
    """Recalcula em Python, a partir dos sucessores do Spot, as tabelas que o Spot gravou (conferencia em tests/test_buchi_spot.py)."""
    t = dict(delta=[[delta(S, l) for l in range(NUM_LETRAS)] for S in range(NUM_MACRO)],
             stutter=[[stutter_aceita(S, l) for l in range(NUM_LETRAS)] for S in range(NUM_MACRO)],
             vazio=[vazio(S) for S in range(NUM_MACRO)])
    uni = [universal(S) for S in range(NUM_MACRO)]
    t["universal"] = [u for u, _ in uni]
    t["contra_exemplos"] = [c for _, c in uni]
    return t


TAB = {k: SPOT["tabelas"][k] for k in ("delta", "stutter", "vazio", "universal")}     # AS TABELAS DO MONITOR SAO AS DO SPOT

# valores B4 (iguais a c/veredito_b4.h)
B4_VIOL_DEF, B4_VIOL_PRES, B4_OK_PRES, B4_OK_DEF = 0, 1, 2, 3
ROTULO_B4 = {B4_VIOL_DEF: "⊥", B4_VIOL_PRES: "⊥p", B4_OK_PRES: "⊤p", B4_OK_DEF: "⊤"}


# ------------------------------------------------------------------------------------------------------------------ #
# 3. MONITOR sequencial                                                                                              #
# ------------------------------------------------------------------------------------------------------------------ #
class MonitorBuchi:
    """Espelho de c/monitor_buchi.c. Chamar passo() logo depois de cada troca de passo (sem threads)."""

    def __init__(self):
        self.S, self.ultima = S0, 0

    def passo(self, ini, fim, alm):
        self.ultima = letra(ini, fim, alm)
        self.S = TAB["delta"][self.S][self.ultima]

    def veredito(self) -> int:
        if TAB["vazio"][self.S]:
            return B4_OK_DEF              # bad prefix de !phi: nenhuma continuacao viola phi
        if TAB["universal"][self.S]:
            return B4_VIOL_DEF            # good prefix de !phi: toda continuacao viola phi
        return B4_VIOL_PRES if TAB["stutter"][self.S][self.ultima] else B4_OK_PRES


def letra_do_estado(est) -> int:
    p, _, alm = est
    return letra(p == PASSO_INICIO, p == PASSO_FIM, alm)


def ciclo_aberto_prox(aberto: int, est) -> int:
    """Rastreador INDEPENDENTE do monitor (verifica o monitor dentro da prova): aberto' = (!fim & !alm) & (aberto | ini)."""
    p, _, alm = est
    return int(p != PASSO_FIM and not alm and (aberto or p == PASSO_INICIO))


# ------------------------------------------------------------------------------------------------------------------ #
# cenarios deterministas (o que o ESBMC roda com KIND=2) e simulacao                                                  #
# ------------------------------------------------------------------------------------------------------------------ #
CENARIOS = {
    "nominal":          lambda p, t: (1, 0),
    "sem_condicao_50":  lambda p, t: (0 if p == 50 else 1, 0),
    "sem_liberacao_42": lambda p, t: (0 if p == 42 else 1, 0),
    "falha_no_P50":     lambda p, t: (1, 1 if p == 50 else 0),
}
CEN_ID = {nome: i for i, nome in enumerate(CENARIOS)}      # mesmo numero de -DCEN= no C


def simula(cenario: str, k: int, sem_timeout: int | None = None, por_scan: bool = False):
    """Roda k scans do cenario. Devolve a lista de vereditos apos o scan 0 (estado inicial), 1, ..., k.
    por_scan=False: monitor_passo() so nas trocas de passo (como o C); True: a cada scan (para testar invariancia a stuttering)."""
    est, m, aberto = ESTADO_INICIAL, MonitorBuchi(), 0
    m.passo(*_bits(letra_do_estado(est)))
    aberto = ciclo_aberto_prox(aberto, est)
    out = [m.veredito()]
    for _ in range(k):
        c, f = CENARIOS[cenario](est[0], est[1])
        est, mudou = scan(est, c, f, sem_timeout)
        if mudou or por_scan:
            m.passo(*_bits(letra_do_estado(est)))
        aberto = ciclo_aberto_prox(aberto, est)
        out.append(m.veredito())
    return out


# ------------------------------------------------------------------------------------------------------------------ #
# 4. EXPLORACAO EXATA do espaco de estados (sem limite de k)                                                         #
# ------------------------------------------------------------------------------------------------------------------ #
def menor_k_violacao(sem_timeout: int | None = None, f1: bool = True, k_max: int = 200):
    """Menor numero de scans K em que A1 (ciclo aberto e passo alem do prazo) e violada, por busca em largura; None se nunca.
    E o K minimo com que o ESBMC tem de achar o contra-exemplo (um K menor tem de passar)."""
    ini = (ESTADO_INICIAL, ciclo_aberto_prox(0, ESTADO_INICIAL))
    nivel, vistos = {ini}, {ini}
    for k in range(0, k_max + 1):
        if any(ab and est[1] > limite_t(est[0]) for est, ab in nivel):
            return k
        prox = set()
        for est, ab in nivel:
            for c, f in (entradas_f1(est) if f1 else product((0, 1), repeat=2)):
                n_est, _ = scan(est, c, f, sem_timeout)
                no = (n_est, ciclo_aberto_prox(ab, n_est))
                if no not in vistos:
                    vistos.add(no)
                    prox.add(no)
        nivel = prox
        if not nivel:
            return None
    return None


def vereditos_alcancaveis(k: int, f1: bool = True, sem_timeout: int | None = None) -> set:
    """Conjunto de vereditos (B4_*) que o monitor pode ter no fim de EXATAMENTE k scans, com entradas livres (BFS por nivel).
    O veredito sai do rastreador independente: ⊥p sse o ciclo esta aberto (invariante que o ESBMC prova no KIND=1)."""
    nivel = {(ESTADO_INICIAL, ciclo_aberto_prox(0, ESTADO_INICIAL))}
    for _ in range(k):
        prox = set()
        for est, ab in nivel:
            for c, f in (entradas_f1(est) if f1 else product((0, 1), repeat=2)):
                n_est, _m = scan(est, c, f, sem_timeout)
                prox.add((n_est, ciclo_aberto_prox(ab, n_est)))
        nivel = prox
    return {B4_VIOL_PRES if ab else B4_OK_PRES for _, ab in nivel}


def explora(sem_timeout: int | None = None, f1: bool = True):
    """Percorre TODOS os estados alcancaveis (passo, scans, alarme, ciclo_aberto) com as 4 combinacoes de entrada por scan.
    Devolve dict: estados, arestas do CLP exercitadas, violacao do limite de pendencia (A1), e um laco com o ciclo aberto
    (= vivacidade violada de verdade: o monitor ficaria em ⊥p para sempre) se existir."""
    ini = (ESTADO_INICIAL, ciclo_aberto_prox(0, ESTADO_INICIAL))
    vistos, fila, suc, pai = {ini}, deque([ini]), {}, {ini: None}
    arestas_vistas, viola = set(), None
    while fila:
        no = fila.popleft()
        est, ab = no
        if ab and est[1] > limite_t(est[0]) and viola is None:
            viola = no
        succs = set()
        ents = list(entradas_f1(est)) if f1 else list(product((0, 1), repeat=2))
        for c, f in ents:
            n_est, mudou = scan(est, c, f, sem_timeout)
            if mudou:
                arestas_vistas.add((est[0], n_est[0]))
            n_no = (n_est, ciclo_aberto_prox(ab, n_est))
            succs.add(n_no)
            if n_no not in vistos:
                vistos.add(n_no)
                pai[n_no] = no
                fila.append(n_no)
        suc[no] = succs
    # laco dentro do subgrafo "ciclo aberto"?  (DFS iterativa com cores)
    abertos = {n for n in vistos if n[1]}
    cor, laco = {}, None
    for raiz in abertos:
        if raiz in cor:
            continue
        pilha = [(raiz, iter(suc[raiz]))]
        cor[raiz] = 1
        while pilha and laco is None:
            n, it = pilha[-1]
            for m in it:
                if m not in abertos:
                    continue
                if cor.get(m) == 1:
                    laco = m
                    break
                if m not in cor:
                    cor[m] = 1
                    pilha.append((m, iter(suc[m])))
                    break
            else:
                cor[n] = 2
                pilha.pop()
        if laco is not None:
            break
    return dict(num_estados=len(vistos), arestas_vistas=arestas_vistas, violacao_limite=viola, laco_ciclo_aberto=laco)
