# -*- coding: utf-8 -*-
"""
sensibilidade.py -- item 4: analise de sensibilidade dos parametros "de engenharia" do monitor.

  1) phi9 (duracao do ciclo) -- DADO REAL: percentil do TEMPOTESTE dos ciclos sem falha (99 a 99,9) x fator (1,05 a 1,15). Calibra so no conjunto
     de PROJETO (antes do corte) e mede FP e deteccao no conjunto de TESTE (a partir do corte); mesma divisao do item 2.
  2) phi8 (prazo por passo) -- SO SIMULADOR: margem (1,1 a 1,3) x folga Delta (0 a 2 s). O banco nao tem tempo por passo, entao nao ha como medir phi8 no dado real.
     Mede, para tres amplitudes de variacao da duracao dos passos (+-3% = simulador padrao, +-10% e +-20%), a taxa de falso positivo em ciclos
     nominais (varias sementes) e a deteccao dos cenarios de passo lento/travado. Esta parte mostra a FOLGA do desenho
     (onde o limite deixa de gerar alarme falso) e NAO e uma taxa de falso positivo da planta.

Uso: python sensibilidade.py --sql dump_sintetico.sql [--fracao-projeto 0.5 | --data-corte AAAA-MM-DD] [--sementes 60] [--saida resultados]
"""
from __future__ import annotations

import argparse
import os
import random

import analise_dumps as A
import online_monitor as om
import plc_model as plc
import plc_simulator as sim
from main_online import PASSO_TICK_S, cenarios
from relatorios_lote import fmt, matriz, pc


def alarme(c):
    return bool(c["flags"])


def tabela_phi9(D, corte, saida):
    L = ["# Sensibilidade de φ9 (dado real)", "",
         f"Corte {corte}: calibração (percentil × fator do TEMPOTESTE dos ciclos sem falha) só com ciclos **anteriores**; métricas só no **teste** (a partir do corte). "
         "Paradas do operador e rotulagem cruzada fora da matriz; DADO_INVALIDO fora.", "",
         "| percentil | fator | limite dianteiro / traseiro (s) | TP | FN | FP | TN | detecção | FP (teste) | FP só de φ9 |", "|---|---|---|---|---|---|---|---|---|---|"]
    linhas = []
    for pct in (0.99, 0.995, 0.999):
        for fator in (1.05, 1.10, 1.15):
            out, cal = A.avaliar_tudo(D, corte=corte, pct=pct, fator=fator)
            teste = [c for c in out if c["conjunto"] == "teste"]
            tp, fn, fp, tn = matriz(teste, alarme)
            so9 = sum(1 for c in teste if (not c["falha"]) and (not c["cross"]) and (not c["stop"]) and (not c["invalido"]) and c["flags"] == {"phi5"})
            L.append(f"| p{pct*100:g} | {fator:.2f} | {cal['1'][0]:.1f} / {cal['2'][0]:.1f} | {tp} | {fn} | {fp} | {tn} | {fmt((tp, tp+fn))} | {fmt((fp, fp+tn))} | {so9} |")
            linhas.append((pct, fator, round(cal["1"][0], 1), round(cal["2"][0], 1), tp, fn, fp, tn, so9))
    out, _ = A.avaliar_tudo(D, corte=corte)
    teste = [c for c in out if c["conjunto"] == "teste"]
    tp, fn, fp, tn = matriz(teste, lambda c: bool(c["flags"] - {"phi5"}))
    L.append(f"| sem φ9 | — | — | {tp} | {fn} | {fp} | {tn} | {fmt((tp, tp+fn))} | {fmt((fp, fp+tn))} | 0 |")
    L += ["", "Padrão do artigo: p99 × 1,10. Quanto maior o percentil e o fator, menos FP de φ9 (limite mais frouxo), e nenhuma combinação muda a detecção "
          "(φ9 não acrescenta detecção no histórico; seu papel é o prazo online)."]
    d = os.path.join(saida, "sensibilidade")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "phi9.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(d, "phi9.csv"), "w", encoding="utf-8") as f:
        f.write("percentil;fator;limite_dianteiro;limite_traseiro;TP;FN;FP;TN;FP_so_phi9\n" + "\n".join(";".join(str(x) for x in l) for l in linhas) + "\n")
    return L


def _dur_nominal_jitter(J):
    original = sim._dur_nominal

    def f(passo, par, rng):
        # mesma regra de plc_simulator._dur_nominal, com amplitude de variacao J (o original usa 0,03)
        if passo in (10, 15, 42, 72) or plc.tempo_esperado_s(passo, par) is None:
            return original(passo, par, rng)
        jitter = 1.0 + rng.uniform(-J, J)
        if passo == 80:
            jitter *= 0.92
        return plc.tempo_esperado_s(passo, par) * jitter
    return f


def roda(circuito, cen, parametros, margem, delta):
    mon = om.MonitorOnline(circuito, parametros, t_ciclo_max=plc.t_ciclo_max_analitico(parametros))
    mon.t_max = plc.vetor_t_max(parametros, margem=margem, atraso=delta)
    agora, viol = 0.0, []
    for ev in cen.eventos:
        while agora + PASSO_TICK_S < ev.t:
            agora += PASSO_TICK_S
            viol += mon.tick(agora)
        agora = max(agora, ev.t)
        viol += mon.evento(ev)
    while agora < cen.t_fim:
        agora += PASSO_TICK_S
        viol += mon.tick(agora)
    if cen.termina_ciclo:
        mon.encerra(agora)
    props = {v.prop for v in mon.violacoes}
    for c in mon.ciclos:
        props |= {v.prop for v in c.violacoes}
    return props


def tabela_phi8(sementes, saida):
    L = ["# Sensibilidade de φ8 (SOMENTE simulador; o banco não tem tempo por passo)", "",
         "φ8 limita cada passo a `tempo × margem + Δ`. O simulador usa atraso de publicação fixo de 1 s (programa do CLP) e variação aleatória da duração de cada passo "
         f"(±J). {sementes} sementes × 2 circuitos × 2 cenários legítimos por célula; 4 cenários de anomalia por circuito. 'FP nominal' = fração de ciclos legítimos (nominal e timeout_p80) com algum alarme de φ8; 'detecção' = fração dos cenários de passo "
         "lento/travado (que esperam φ8) detectados. **Não é uma taxa de falso positivo da planta**: mostra a folga do desenho frente à variação assumida.", ""]
    linhas = []
    original = sim._dur_nominal
    try:
        for J in (0.03, 0.10, 0.20):
            L += [f"## Variação da duração dos passos ±{J*100:g}%", "", "| margem | Δ (s) | FP nominal | detecção (cenários φ8) |", "|---|---|---|---|"]
            sim._dur_nominal = _dur_nominal_jitter(J) if J != 0.03 else original
            for margem in (1.10, 1.15, 1.20, 1.25, 1.30):
                for delta in (0.0, 0.5, 1.0, 1.5, 2.0):
                    fp = n_nom = det = n_det = 0
                    for circuito in ("frontal", "traseira"):
                        par = om.parametros_da_config(circuito)
                        anom = [(n, kw) for n, kw in cenarios(par) if n in ("travado", "lento")]
                        for s in range(sementes):
                            # ciclos que NAO devem alarmar: nominal e timeout_p80 (P80 chega ao timeout da receita e o ciclo e aprovado)
                            for nome_ok in ("nominal", "timeout_p80"):
                                cen = sim.gera(circuito, par, nome_ok, seed=1000 + s)
                                n_nom += 1
                                fp += "phi4" in roda(circuito, cen, par, margem, delta)
                        for n, kw in anom:
                            cen = sim.gera(circuito, par, n, **kw)
                            n_det += 1
                            det += "phi4" in roda(circuito, cen, par, margem, delta)
                    L.append(f"| {margem:.2f} | {delta:g} | {pc(100*fp/n_nom,1)}% ({fp}/{n_nom}) | {pc(100*det/n_det,0)}% ({det}/{n_det}) |")
                    linhas.append((J, margem, delta, fp, n_nom, det, n_det))
            L.append("")
    finally:
        sim._dur_nominal = original
    d = os.path.join(saida, "sensibilidade")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "phi8_simulador.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(d, "phi8_simulador.csv"), "w", encoding="utf-8") as f:
        f.write("variacao_J;margem;delta_s;FP_nominais;n_nominais;detectados;n_cenarios\n" + "\n".join(";".join(str(x) for x in l) for l in linhas) + "\n")
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--data-corte", default=None)
    ap.add_argument("--fracao-projeto", type=float, default=0.5)
    ap.add_argument("--sementes", type=int, default=60)
    ap.add_argument("--saida", default="resultados")
    ap.add_argument("--so", choices=("phi9", "phi8"), default=None)
    args = ap.parse_args()
    if args.so != "phi8":
        D = A.carregar(args.sql, args.id_receita)
        corte = args.data_corte or A.data_de_corte(D, args.fracao_projeto)
        print("\n".join(tabela_phi9(D, corte, args.saida)))
    if args.so != "phi9":
        print("\n".join(tabela_phi8(args.sementes, args.saida)))


if __name__ == "__main__":
    main()
