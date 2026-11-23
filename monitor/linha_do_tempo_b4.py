# -*- coding: utf-8 -*-
"""
linha_do_tempo_b4.py -- evolucao do veredito de 4 valores (B4) ao longo de um ciclo, no monitor ONLINE sobre o SIMULADOR
do CLP (Fase 2, item 6). NAO ha comunicacao com a maquina.

A cada evento e a cada tick do relogio (0,5 s) o estado do ciclo vai para `veredito.veredito_parcial`; so as MUDANCAS sao
listadas. No fim do ciclo (`done`), o veredito de cada condicao tem de ser OK_DEF ou VIOL_DEF; ciclo interrompido pelo
operador nao tem `done` e pode terminar em OK_PRES / VIOL_PRES.

    python linha_do_tempo_b4.py                      # nominal (frontal), mostra e grava texto + CSV em resultados/b4/
    python linha_do_tempo_b4.py --cenario aborto_operador --passo 50
    python linha_do_tempo_b4.py --resumo             # todos os cenarios dos dois circuitos: B4 x violacoes do monitor
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

import plc_model as plc
import propriedades as P
import veredito as V
from main_online import PASSO_TICK_S, cenarios
from online_monitor import MonitorOnline, classe_da_falha, parametros_da_config
from plc_simulator import gera

RAIZ = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(RAIZ, "resultados", "b4")


def _descr_evento(ev) -> str:
    if ev.tipo == "passo":
        return f"passo P{int(ev.valor)}"
    if ev.tipo == "resultado":
        return f"valor P{ev.passo} = {ev.valor:g}"
    if ev.tipo == "falha":
        return f"falha {int(ev.valor)}"
    return f"{ev.tipo} {ev.valor:g}"


def simula(circuito: str, cen, parametros: dict, tick: float = PASSO_TICK_S) -> dict:
    """Roda o monitor online sobre o cenario e acompanha o veredito B4. Devolve:
    linhas (so as mudancas), final {prop: Veredito}, ciclo (Veredito), done, classe, violadas (props que o monitor acusou)."""
    mon = MonitorOnline(circuito, parametros, t_ciclo_max=plc.t_ciclo_max_analitico(parametros))
    anterior: dict = {}
    linhas: list = []
    ultimo: dict = {}

    def avalia(t, rotulo, done=False):
        est = V.estado_do_monitor_online(mon, t, done)
        est.anterior = anterior
        novos = V.avalia_todos(est)
        ciclo = V.veredito_do_ciclo(novos)
        if novos != ultimo.get("v") or ciclo != ultimo.get("c") or done:
            linhas.append({"t": round(t, 3), "evento": rotulo, "ciclo": ciclo, **novos})
        ultimo["v"], ultimo["c"] = dict(novos), ciclo
        return novos, ciclo

    def fim_do_ciclo(t, rotulo):
        """Veredito FINAL do ciclo que esta acabando (done = fim normal, sem parada do operador)."""
        classe = classe_da_falha(mon.falha)
        done = classe != "interrupcao_operador"
        final, ciclo = avalia(t, f"{rotulo} (done={int(done)})", done)
        return dict(final=final, ciclo=ciclo, done=done, classe=classe)

    agora = 0.0
    fechado = None
    for ev in cen.eventos:
        if fechado is None:
            while agora + tick < ev.t:
                agora += tick
                mon.tick(agora)
                avalia(agora, "tick")
        agora = max(agora, ev.t)
        # o monitor zera o ciclo DENTRO de evento() quando P10 chega depois de um passo final: avalia o fim antes
        if (fechado is None and ev.tipo == "passo" and int(ev.valor) == 10 and mon.passos
                and plc.PASSOS[mon.passos[-1]] in (0, 15, 135)):
            fechado = fim_do_ciclo(ev.t, "FIM do ciclo (chegou P10)")
        mon.evento(ev)
        if fechado is None:
            avalia(agora, _descr_evento(ev))
    if fechado is None:
        while agora < cen.t_fim:
            agora += tick
            mon.tick(agora)
            avalia(agora, "tick")
        if cen.termina_ciclo:
            fechado = fim_do_ciclo(agora, "FIM do ciclo (encerra)")
        else:                                               # fluxo acabou com o ciclo ainda em andamento
            final, ciclo = avalia(agora, "fim do fluxo (ciclo em andamento)", False)
            fechado = dict(final=final, ciclo=ciclo, done=False, classe="em_andamento")
    viol = list(mon.violacoes)
    for c in mon.ciclos:
        viol += [v for v in c.violacoes if v not in viol]
    return dict(linhas=linhas, violadas={v.prop for v in viol}, t_fim=agora, **fechado)


def formata_texto(nome: str, circuito: str, r: dict) -> str:
    L = [f"Linha do tempo do veredito B4 -- cenario {nome}, circuito {circuito} (SIMULADOR do CLP; sem comunicacao com a maquina)",
         "ordem de verdade: ⊥ < ⊥p < ⊤p < ⊤   (VIOL_DEF < VIOL_PRES < OK_PRES < OK_DEF); veredito do ciclo = minimo das condicoes", ""]
    ant = {}
    for ln in r["linhas"]:
        mud = []
        for k, v in ln.items():
            if k in ("t", "evento", "ciclo"):
                continue
            if ant.get(k) != v:
                de = ant.get(k)
                mud.append(f"{P.rotulo(k, 'online', unicode_ok=True)}: " + (f"{de.name}→" if de is not None else "") + v.name)
        ant = {k: v for k, v in ln.items() if k not in ("t", "evento", "ciclo")}
        L.append(f"t={ln['t']:7.1f} s  {ln['evento']:<22} ciclo={ln['ciclo'].name:<9} {ln['ciclo'].simbolo:<3} | " + "; ".join(mud))
    L.append("")
    L.append(f"Fim: done={int(r['done'])}, classe do ciclo = {r['classe']}; veredito do ciclo = {r['ciclo'].name} ({r['ciclo'].simbolo}).")
    L.append("Condicoes acusadas pelo monitor online: " + (", ".join(sorted(r['violadas'])) or "nenhuma"))
    return "\n".join(L) + "\n"


def grava(nome: str, circuito: str, r: dict, sufixo: str = ""):
    os.makedirs(SAIDA, exist_ok=True)
    base = os.path.join(SAIDA, f"linha_do_tempo_{nome}{sufixo}_{circuito}")
    with open(base + ".txt", "w", encoding="utf-8", newline="\n") as f:
        f.write(formata_texto(nome, circuito, r))
    props = [k for k in r["linhas"][-1] if k not in ("t", "evento", "ciclo")]
    with open(base + ".csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["t_s", "evento", "ciclo"] + props)
        for ln in r["linhas"]:
            w.writerow([ln["t"], ln["evento"], ln["ciclo"].name] + [ln[p].name if p in ln else "" for p in props])
    return base


def resumo() -> list:
    """Todos os cenarios do simulador, nos dois circuitos: o B4 final contra o que o monitor online acusou."""
    saida = []
    for circuito in ("frontal", "traseira"):
        par = parametros_da_config(circuito)
        for nome, kw in cenarios(par):
            cen = gera(circuito, par, nome, **kw)
            r = simula(circuito, cen, par)
            viol_def = {p for p, v in r["final"].items() if v == V.Veredito.VIOL_DEF}
            saida.append(dict(circuito=circuito, nome=nome, kw=kw, **r, viol_def=viol_def,
                              compat=(viol_def == (r["violadas"] & set(r["final"])))))
    return saida


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--circuito", default="frontal", choices=("frontal", "traseira"))
    ap.add_argument("--cenario", default="nominal")
    ap.add_argument("--passo", type=int, default=None)
    ap.add_argument("--lado", default=None)
    ap.add_argument("--resumo", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.resumo:
        res = resumo()
        print(f"{'circuito':<9} {'cenario':<18} {'passo':>5} {'done':>4} {'classe':<22} {'veredito do ciclo':<18} B4 = monitor")
        for x in res:
            print(f"{x['circuito']:<9} {x['nome']:<18} {str(x['kw'].get('passo', '')):>5} {int(x['done']):>4} {x['classe']:<22} "
                  f"{x['ciclo'].name + ' ' + x['ciclo'].simbolo:<18} {'ok' if x['compat'] else 'DIVERGE'}")
        print(f"\n{sum(x['compat'] for x in res)}/{len(res)} cenarios com VIOL_DEF == violacao acusada pelo monitor online.")
        sys.exit(0 if all(x["compat"] for x in res) else 1)
    par = parametros_da_config(a.circuito)
    kw = {k: v for k, v in (("passo", a.passo), ("lado", a.lado)) if v is not None}
    cen = gera(a.circuito, par, a.cenario, **kw)
    r = simula(a.circuito, cen, par)
    sufixo = f"_P{a.passo}" if a.passo is not None else ""
    base = grava(a.cenario, a.circuito, r, sufixo)
    print(formata_texto(a.cenario, a.circuito, r))
    print("gravado:", base + ".txt / .csv")
