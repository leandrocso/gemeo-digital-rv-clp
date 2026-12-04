# -*- coding: utf-8 -*-
"""
veredito.py -- Veredito de QUATRO valores (B4) do monitor, durante um ciclo em andamento (Fase 2).

Camada NOVA sobre `monitor_core.py`: nao altera nenhuma funcao existente; as funcoes `b4_*` CHAMAM as `check_*`
e so interpretam o resultado. Espelho EXATO de `c/veredito_b4.c` (provado no ESBMC; Python == C conferido por
`c/harness_b4_diferencial.c`).

  OK_DEF    (⊤)   satisfeito e nao pode mais ser violado neste ciclo
  OK_PRES   (⊤p)  ate agora ok; continuaria ok se o estado atual se repetisse
  VIOL_PRES (⊥p)  ainda nao violado de forma definitiva, mas se o estado atual se repetir sera violado
  VIOL_DEF  (⊥)   violacao definitiva (bad prefix)
Ordem de verdade: VIOL_DEF < VIOL_PRES < OK_PRES < OK_DEF; a conjuncao de condicoes e o MINIMO.

Regras por classe (classes em `propriedades.py`):
  safety              violacao -> VIOL_DEF; sem violacao e ciclo em andamento -> OK_PRES; ciclo terminou (done) -> OK_DEF
  guarded_safety      igual, mas com a guarda falsa e ciclo em andamento o veredito ANTERIOR e mantido
  resposta_com_prazo  prazo estourado -> VIOL_DEF; resposta devida dentro do prazo -> VIOL_PRES; resposta ocorrida
                      (phi9) ou ciclo terminado (done) -> OK_DEF
Irrevogabilidade: com `anterior` definitivo, o resultado e sempre o proprio `anterior`.

`done` = o ciclo chegou ao fim NORMAL (nao e parada do operador). Ciclo interrompido tem done=False e pode terminar
em OK_PRES / VIOL_PRES. phi10S (sequencia fixa, so no monitor sintetico) fica fora desta fase.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

import monitor_core as core
import propriedades as P

LIMITE_SEM_PRAZO = 1.0e9        # = plc_model.LIMITE_SEM_PRAZO = B4_LIMITE_SEM_PRAZO em c/veredito_b4.h


class Veredito(IntEnum):
    VIOL_DEF = 0
    VIOL_PRES = 1
    OK_PRES = 2
    OK_DEF = 3

    @property
    def simbolo(self) -> str:
        return {0: "⊥", 1: "⊥p", 2: "⊤p", 3: "⊤"}[int(self)]

    @property
    def definitivo(self) -> bool:
        return self in (Veredito.VIOL_DEF, Veredito.OK_DEF)


def definitivo(v) -> bool:
    return Veredito(v).definitivo


def conjuncao(*vs) -> Veredito:
    """Conjuncao de condicoes = minimo na ordem de verdade (vazia -> OK_DEF)."""
    return Veredito(min((int(v) for v in vs), default=int(Veredito.OK_DEF)))


# --------------------------------------------------------------------------- #
# Combinadores por classe (espelho de b4_safety / b4_guarded / b4_resposta)    #
# --------------------------------------------------------------------------- #
def b4_safety(violado, done, anterior=Veredito.OK_PRES) -> Veredito:
    if definitivo(anterior):
        return Veredito(anterior)
    if violado:
        return Veredito.VIOL_DEF
    return Veredito.OK_DEF if done else Veredito.OK_PRES


def b4_guarded(violado, guarda, done, anterior=Veredito.OK_PRES) -> Veredito:
    if definitivo(anterior):
        return Veredito(anterior)
    if violado:
        return Veredito.VIOL_DEF
    if done:
        return Veredito.OK_DEF
    if not guarda:
        return Veredito(anterior)       # guarda falsa: checagem suspensa, mantem o veredito anterior
    return Veredito.OK_PRES


def b4_resposta(violado, resposta_devida, done, anterior=Veredito.OK_PRES) -> Veredito:
    if definitivo(anterior):
        return Veredito(anterior)
    if violado:
        return Veredito.VIOL_DEF
    if done:
        return Veredito.OK_DEF
    return Veredito.VIOL_PRES if resposta_devida else Veredito.OK_PRES


# --------------------------------------------------------------------------- #
# Versoes sobre o traco (chamam as check_* antigas)                            #
# --------------------------------------------------------------------------- #
def b4_janela(n, states, valor, idx_fase, minimo, maximo, done, anterior=Veredito.OK_PRES):
    r = core.check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo)
    return b4_guarded(r[0], idx_fase in list(states)[:n], done, anterior)


def b4_perda(n, states, valor, idx_fase, limite, done, anterior=Veredito.OK_PRES):
    r = core.check_perda_maxima(n, states, valor, idx_fase, limite)
    return b4_guarded(r[0], idx_fase in list(states)[:n], done, anterior)


def b4_phi7(id_falha_ciclo, codigo_falha_proibido, done, anterior=Veredito.OK_PRES):
    r = core.check_falha_nao_reportada(id_falha_ciclo, codigo_falha_proibido)
    return b4_safety(r[0], done, anterior)


def b4_phi8(n, states, t_in, t_out, t_max_por_fase, num_estados, ultimo_aberto, done, anterior=Veredito.OK_PRES):
    r = core.check_phi4_duracao_fases(n, states, t_in, t_out, t_max_por_fase, num_estados)
    devida = False
    if r[0] == 0 and ultimo_aberto and n > 0:           # r[0]==0 garante estados validos (guarda do nucleo)
        devida = t_max_por_fase[states[n - 1]] < LIMITE_SEM_PRAZO
    return b4_resposta(r[0], devida, done, anterior)


def b4_phi9(n, states, t_in, t_out, idx_inicio, idx_fim, t_ciclo_max, done, anterior=Veredito.OK_PRES):
    r = core.check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_inicio, idx_fim, t_ciclo_max)
    violado, devida = r[0], False
    if r[0] == 1 and r[1] == -1 and n > 0 and not done:
        # o nucleo acusa "ciclo sem fim" como violacao; com o ciclo em andamento e ate o prazo estourar e uma resposta
        # PENDENTE (com done, o ciclo acabou sem o fim: violacao definitiva)
        fim = t_out[n - 1]
        if fim == core.TIMESTAMP_INEXISTENTE:
            fim = t_in[n - 1]
        if not core.nao_finito(fim) and not core.nao_finito(r[2]) and not core.nao_finito(r[3]) and r[2] <= r[3]:
            violado, devida = 0, True
    if r[0] == 0 and r[1] >= 0:
        # o fim ocorreu dentro do prazo: resposta cumprida, nada mais pode violar phi9
        return Veredito(anterior) if definitivo(anterior) else Veredito.OK_DEF
    return b4_resposta(violado, devida, done, anterior)


def b4_phi10(n, states, edge_from, edge_to, num_edges, inicial, done, anterior=Veredito.OK_PRES):
    r = core.check_transicoes_validas(n, states, edge_from, edge_to, num_edges, inicial)
    return b4_guarded(r[0], n >= 2, done, anterior)


# --------------------------------------------------------------------------- #
# Estado do ciclo e veredito_parcial(estado_ciclo, prop)                       #
# --------------------------------------------------------------------------- #
@dataclass
class EstadoCiclo:
    """Tudo o que `veredito_parcial` precisa saber do ciclo em andamento (prefixo do traco + parametros)."""
    n: int = 0
    states: list = field(default_factory=list)       # indices densos dos passos (plc_model.IDX)
    t_in: list = field(default_factory=list)
    t_out: list = field(default_factory=list)        # no passo ABERTO, t_out = agora
    ultimo_aberto: bool = False
    agora: float = 0.0
    done: bool = False
    valores: dict = field(default_factory=dict)      # idx_fase -> valor ja verificavel (passo fechado)
    janelas: dict = field(default_factory=dict)      # prop -> (idx_fase, minimo, maximo)
    perdas: dict = field(default_factory=dict)       # prop -> (idx_fase, limite)
    t_max_por_fase: list | None = None
    num_estados: int = 0
    phi9: tuple | None = None                        # (idx_inicio, idx_fim, t_ciclo_max)
    arestas: tuple | None = None                     # (edge_from, edge_to, inicial)
    falha: tuple | None = None                       # (id_falha_ciclo, codigo_proibido)
    anterior: dict = field(default_factory=dict)     # prop -> Veredito da avaliacao anterior


def props_do_estado(estado: EstadoCiclo) -> list:
    """Condicoes que este estado sabe avaliar, na ordem do catalogo (nomes do codigo)."""
    ps = list(estado.janelas) + list(estado.perdas)
    if estado.falha is not None:
        ps.append("phi2")
    if estado.t_max_por_fase is not None:
        ps.append("phi4")
    if estado.phi9 is not None and estado.phi9[2] is not None:
        ps.append("phi5")
    if estado.arestas is not None:
        ps.append("phi6")
    return ps


def classe_b4(prop: str, contexto: str | None = None) -> str:
    """Classe (propriedades.py) que rege o veredito da condicao `prop`."""
    es = P.por_nome_codigo(prop, contexto)
    if es:
        return es[0]["classe"]
    if prop.startswith(("janela_", "perda_")):       # janelas/perdas genericas de fases que a Recipe A nao ativa (ex. janela_P70)
        return "guarded_safety"
    raise KeyError(prop)


def veredito_parcial(estado: EstadoCiclo, prop: str) -> Veredito:
    """Veredito B4 de `prop` no ponto atual do ciclo. NAO altera `estado`; o chamador guarda o resultado em
    `estado.anterior[prop]` (ou usa `avalia_todos`). Chama as funcoes check_* antigas, sem modificá-las."""
    ant = estado.anterior.get(prop, Veredito.OK_PRES)
    if prop in estado.janelas:
        idx, mn, mx = estado.janelas[prop]
        tem = idx in estado.valores
        return b4_janela(1 if tem else 0, [idx], [estado.valores.get(idx, 0.0)], idx, mn, mx, estado.done, ant)
    if prop in estado.perdas:
        idx, lim = estado.perdas[prop]
        tem = idx in estado.valores
        return b4_perda(1 if tem else 0, [idx], [estado.valores.get(idx, 0.0)], idx, lim, estado.done, ant)
    if prop == "phi2" and estado.falha is not None:
        return b4_phi7(estado.falha[0], estado.falha[1], estado.done, ant)
    if prop == "phi4" and estado.t_max_por_fase is not None:
        return b4_phi8(estado.n, estado.states, estado.t_in, estado.t_out, estado.t_max_por_fase,
                       estado.num_estados, estado.ultimo_aberto, estado.done, ant)
    if prop == "phi5" and estado.phi9 is not None:
        ini, fim, tc = estado.phi9
        return b4_phi9(estado.n, estado.states, estado.t_in, estado.t_out, ini, fim, tc, estado.done, ant)
    if prop == "phi6" and estado.arestas is not None:
        ef, et, inicial = estado.arestas
        return b4_phi10(estado.n, estado.states, ef, et, len(ef), inicial, estado.done, ant)
    raise KeyError(f"{prop}: sem parametros neste EstadoCiclo")


def avalia_todos(estado: EstadoCiclo) -> dict:
    """Avalia todas as condicoes do estado, atualiza `estado.anterior` e devolve {prop: Veredito}."""
    novos = {p: veredito_parcial(estado, p) for p in props_do_estado(estado)}
    estado.anterior.update(novos)
    return novos


def veredito_do_ciclo(vereditos: dict) -> Veredito:
    """Veredito do ciclo = conjuncao dos vereditos das condicoes."""
    return conjuncao(*vereditos.values())


# --------------------------------------------------------------------------- #
# Adaptador do monitor online (online_monitor.MonitorOnline)                    #
# --------------------------------------------------------------------------- #
def estado_do_monitor_online(mon, agora: float, done: bool = False) -> EstadoCiclo:
    """Monta o EstadoCiclo a partir do MonitorOnline. Reproduz o que o monitor avalia: valores so depois que o passo
    FECHA; passo aberto entra com t_out = agora; phi9 so se t_ciclo_max foi informado."""
    import plc_model as plc
    from online_monitor import _PROP_JANELA, _PROP_PERDA
    n = len(mon.passos)
    valores = {}
    for i in range(n):
        # passo fechado: o valor publicado ja pode ser checado; no FIM do ciclo (done) o ultimo passo tambem fecha
        if mon.t_out[i] is not None or done:
            passo = plc.PASSOS[mon.passos[i]]
            if passo in mon.pv:
                valores[mon.passos[i]] = mon.pv[passo]
    return EstadoCiclo(
        n=n, states=list(mon.passos), t_in=list(mon.t_in),
        t_out=[agora if x is None else x for x in mon.t_out],
        ultimo_aberto=(n > 0 and mon.t_out[-1] is None and not done), agora=agora, done=done, valores=valores,
        janelas={_PROP_JANELA[p]: (plc.IDX[p], mn, mx) for p, (mn, mx) in mon.janelas.items()},
        perdas={_PROP_PERDA[p]: (plc.IDX[p], lim) for p, lim in mon.perdas.items()},
        t_max_por_fase=list(mon.t_max), num_estados=plc.NUM_PASSOS,
        phi9=(plc.IDX[20], plc.IDX[110], mon.t_ciclo_max) if mon.t_ciclo_max is not None else None,
        arestas=(list(mon.edge_from), list(mon.edge_to), mon.inicial))


# --------------------------------------------------------------------------- #
# Lote (dado real): cada ciclo ja esta completo; so se decide done e o veredito final                         #
# --------------------------------------------------------------------------- #
def veredito_lote(prop: str, violado, done: bool, anterior=Veredito.OK_PRES):
    """Veredito final de uma condicao avaliada no lote. `violado` e o resultado antigo (True/False/None);
    None = nao avaliada (dado ausente ou N/A no lote) -> devolve None e a condicao nao entra no ciclo."""
    if violado is None:
        return None
    classe = classe_b4(prop, "lote")
    if classe == "resposta_com_prazo":                      # phi9: sem o fim (ciclo interrompido), a resposta segue devida
        return b4_resposta(bool(violado), not done, done, anterior)
    if classe == "safety":
        return b4_safety(bool(violado), done, anterior)
    return b4_guarded(bool(violado), True, done, anterior)  # guarded_safety: o dado da fase esta presente


def veredito_ciclo_lote(resultados: dict, done: bool):
    """(veredito do ciclo, {prop: Veredito}) a partir de `resultados` (prop -> (violado, detalhe)) do lote."""
    por_prop = {}
    for prop, (violado, _detalhe) in resultados.items():
        v = veredito_lote(prop, violado, done)
        if v is not None:
            por_prop[prop] = v
    return veredito_do_ciclo(por_prop), por_prop


def resumo_b4_lote(categorias: dict) -> dict:
    """Veredito B4 final de cada ciclo real, por categoria. `categorias` = {nome: (done, [caso, ...])}, em que cada caso
    tem `resultados` (prop -> (violado, detalhe)). Devolve, por categoria: contagem por veredito, divergencias com o
    veredito antigo (so ciclos completos), ciclos completos nao conclusivos, e as condicoes que ficaram em VIOL_PRES."""
    from collections import Counter
    out = {}
    for nome, (done, casos) in categorias.items():
        cont = {v: 0 for v in Veredito}
        pend = Counter()
        div = nao_conclusivos = 0
        ciclos = []
        for c in casos:
            v, por = veredito_ciclo_lote(c["resultados"], done)
            cont[v] += 1
            ciclos.append((c, v))
            if done:
                nao_conclusivos += v not in (Veredito.OK_DEF, Veredito.VIOL_DEF)
                div += (v == Veredito.VIOL_DEF) != any(x is True for x, _d in c["resultados"].values())
            if v == Veredito.VIOL_PRES:
                pend.update(p for p, x in por.items() if x == Veredito.VIOL_PRES)
        out[nome] = dict(done=done, n=len(casos), contagem=cont, divergencias=div, nao_conclusivos=nao_conclusivos,
                         pendentes=dict(pend), ciclos=ciclos)
    return out


def linhas_b4(resumo: dict) -> list:
    """Linhas de texto do relatorio (ASCII)."""
    L = ["", "-" * 96, "VEREDITO DE 4 VALORES (B4) POR CICLO REAL -- OK_DEF (T), OK_PRES (Tp), VIOL_PRES (Fp), VIOL_DEF (F); ver veredito.py",
         "-" * 96,
         f"  {'categoria':<24}{'done':>5}{'ciclos':>8}{'OK_DEF':>9}{'VIOL_DEF':>10}{'OK_PRES':>9}{'VIOL_PRES':>11}"]
    for nome, r in resumo.items():
        c = r["contagem"]
        L.append(f"  {nome:<24}{int(r['done']):>5}{r['n']:>8}{c[Veredito.OK_DEF]:>9}{c[Veredito.VIOL_DEF]:>10}"
                 f"{c[Veredito.OK_PRES]:>9}{c[Veredito.VIOL_PRES]:>11}")
    completos = [r for r in resumo.values() if r["done"]]
    n_comp = sum(r["n"] for r in completos)
    L.append(f"  Ciclos completos (done=1): {n_comp}; nao conclusivos (fora de OK_DEF/VIOL_DEF): {sum(r['nao_conclusivos'] for r in completos)}; "
             f"divergencias de 'VIOL_DEF <=> violacao do check antigo': {sum(r['divergencias'] for r in completos)}.")
    for nome, r in resumo.items():
        if not r["done"]:
            c = r["contagem"]
            L.append(f"  {nome} (done=0, parada do operador; contados a parte): {r['n']} ciclos -> VIOL_DEF {c[Veredito.VIOL_DEF]} "
                     f"(violacao ja acusada), VIOL_PRES {c[Veredito.VIOL_PRES]}, OK_PRES {c[Veredito.OK_PRES]}, OK_DEF {c[Veredito.OK_DEF]}.")
            if r["pendentes"]:
                L.append("    condicoes em VIOL_PRES: " + ", ".join(f"{P.rotulo(p, 'lote')} em {q} ciclos" for p, q in sorted(r["pendentes"].items()))
                         + " (o fim do ciclo nao ocorreu; por stuttering o prazo estouraria)")
    L.append("  done=1: o ciclo chegou ao fim normal; done=0: parada do operador (BPC1). phi8 e phi10 nao entram: o banco nao tem timestamp por passo.")
    return L


def grava_b4_lote(resumo: dict, pasta_saida: str, nome_processo: dict) -> str:
    """CSV com o veredito B4 de cada ciclo real: <pasta_saida>/b4/b4_lote.csv"""
    import csv
    import os
    pasta = os.path.join(pasta_saida, "b4")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, "b4_lote.csv")
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id_resultado", "processo", "datahora", "categoria", "done", "veredito_b4"])
        for nome, r in resumo.items():
            for c, v in r["ciclos"]:
                row = c["row"]
                w.writerow([row["ID_RESULTADO"], nome_processo[row["ID_PROCESSO"]], row["DATAHORATESTE"], nome, int(r["done"]), v.name])
    return caminho
