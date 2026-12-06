# -*- coding: utf-8 -*-
"""analisa_conformidade.py -- CONFORMIDADE programa do CLP (C traduzido pelo fabricante) x MODELO (plc_model.py + liveness_clp.py).

    python conformidade/analisa_conformidade.py --logs <pasta com conf_NNN.csv> --scripts conformidade/scripts [--saida docs/conformidade_programa_modelo.md]

Direcao verificada: TRACOS DO PROGRAMA  contidos no  MODELO (o modelo e a super-aproximacao sobre a qual o ESBMC prova). Para cada troca de passo
observada no programa (estimulos aleatorios adaptativos, ver rand_driver.inc) confere:
  1. a ARESTA existe no modelo (nominal, desvio, emergencia);
  2. o DESTINO e o que o modelo preve para a classe do passo (a funcao scan() de liveness_clp e o oraculo): saida nominal, saida de falha, parada do
     operador (BPC1), confirmacao (BIC1) ou emergencia (MAQUINA_OK = 0 leva ao passo 0);
  3. o ALARME: falha nova no programa <=> o modelo levanta o alarme nessa aresta;
  4. o TEMPO: permanencia = timer do passo (testes cronometrados e atrasos fixos), <= timeout (condicao), sem timer (P42), >= timer (P120);
     passo desabilitado na receita e pulado (abstracao do modelo, contada a parte).
Tambem mede a COBERTURA: quantas das arestas do modelo o programa exercitou.
"""
import argparse
import csv
import glob
import os
import re
import sys
from collections import Counter, defaultdict

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..", "..", "V32", "03_Codigo", "rv_monitor")   # v2: analisador fora da pasta do monitor
sys.path.insert(0, RAIZ)
import liveness_clp as L  # noqa: E402
import plc_model as plc  # noqa: E402

TOL = 0.12          # s: tolerancia de tempo (ciclo de 10 ms, debounce e latencia do TON)
JAN_BIC = (0.15, 0.80)     # s apos o inicio do pulso: borda de BIC1 (debounce de 200 ms)
JAN_BPC = (0.35, 1.10)     # idem BPC1 (debounce de 400 ms)
RECEITA = (30, 50, 60, 70, 80, 85, 90, 100)
FIXOS = dict(plc.TIMER_FIXO_S)
FIXOS[20] = 10.0     # PASSO 020: timer de 10 s (observado no programa; config_receita13 P20)
FIXOS[72] = 10.0     # A0_DELAY_STEP72


def le_log(arq):
    rec, tr, fl, ev = {}, [], [], []
    for lin in open(arq, encoding="utf-8", errors="replace"):
        c = lin.strip().split(",")
        if len(c) < 3 or c[0] != "CF":
            continue
        if c[1] == "REC":
            rec[int(c[2])] = dict(hab=float(c[3]), tempo_ms=float(c[4]))
        elif c[1] == "TR":
            tr.append(dict(t=float(c[2]) / 1000, de=int(c[3]), para=int(c[4]), f=int(float(c[5])), ok=int(float(c[6]))))
        elif c[1] == "FL":
            fl.append(dict(t=float(c[2]) / 1000, a=int(float(c[3])), b=int(float(c[4]))))
        elif c[1] == "EV":
            ev.append(dict(t=float(c[2]) / 1000, tipo=c[3], info=c[4]))
    return rec, tr, fl, ev


def duplo_do_script(scripts, nome):
    p = os.path.join(scripts, nome + ".txt")
    if os.path.isfile(p):
        m = re.search(r"set PC29S06 (\d)", open(p, encoding="utf-8").read())
        return bool(m) and m.group(1) == "0"
    return False


def t_run(p, rec):
    """timer do passo p (s) nesta rodada, ou None se nao tem timer"""
    if p in FIXOS:
        return FIXOS[p]
    if p in rec and p in RECEITA:
        ms = rec[p]["tempo_ms"]
        return ms / 1000.0          # P100: o TEMPO da receita ja vem em ms
    return None


def oraculo(p, a):
    """destinos que o modelo preve em p com alarme a: (ok, desvio, operador) -> cada um (passo, alarme)"""
    t = max(L.TEMPO.get(p, 1) - 1, 0)
    est = (p, t, a)
    def prox(c, f):
        (q, _t, al), mudou = L.scan(est, c, f)
        return (q, al) if mudou else None
    return prox(1, 0), prox(0, 0), prox(0, 1), prox(1, 1)


def analisa(logs, scripts):
    linhas, cobertos = [], Counter()
    horas = 0.0
    for arq in sorted(sorted(glob.glob(os.path.join(logs, "conf_*.csv")) + glob.glob(os.path.join(logs, "cob_*.csv")))):
        nome = os.path.basename(arq)[:-4]
        rec, tr, fl, ev = le_log(arq)
        if not tr:
            continue
        duplo = duplo_do_script(scripts, nome)
        horas += (tr[-1]["t"] - tr[0]["t"]) / 3600
        entrada = {}                       # passo -> instante de entrada
        for i, x in enumerate(tr):
            t, de, para, f_dep, okm = x["t"], x["de"], x["para"], x["f"], x["ok"]
            d = (t - entrada[de]) if de in entrada else None
            entrada_ant = dict(entrada)
            entrada[para] = t
            if i == 0:
                continue
            # falha antes/depois
            mesma = [y for y in fl if t - 0.005 <= y["t"] <= t + 0.005]
            f_ant = mesma[0]["a"] if mesma else (max((y for y in fl if y["t"] < t), key=lambda y: y["t"])["b"] if any(y["t"] < t for y in fl) else 0)
            nova = bool(mesma) and mesma[0]["b"] != mesma[0]["a"] and mesma[0]["b"] != 0
            a_ant = 1 if f_ant != 0 else 0
            op = any(e["tipo"] == "BPC1" and JAN_BPC[0] <= t - e["t"] <= JAN_BPC[1] for e in ev)
            bic = any(e["tipo"] == "BIC1" and JAN_BIC[0] <= t - e["t"] <= JAN_BIC[1] for e in ev)
            T = t_run(de, rec)
            if op and T is not None and de not in (120,) and abs((t - entrada_ant.get(de, t)) - T) <= TOL and de in (20, 30, 40, 50, 60, 70, 85, 90, 72, 100, 110, 130, 135):
                op = False          # o botao coincidiu com o fim do timer: a causa e o timer
            if bic and T is not None and de not in (10, 15, 120) and abs((t - entrada_ant.get(de, t)) - T) <= TOL:
                bic = False
            hab = rec[de]["hab"] if (de in rec and de in (20,) + RECEITA) else 1
            if de == 10:
                op = False                  # BPC1 nao faz nada no repouso
            if hab == 0 and d is not None and d <= 0.15:
                op = False                  # v2 (06/12/2026): passo desabilitado sai no 1o scan; BPC1 age por borda (blocks.c NW15 StOnTrueEdge), a borda foi antes da entrada
            if de == 15:
                op, bic = (op and para == 10), (bic and para != 10)     # 15: BPC1 cancela (-> 10), BIC1 segue (-> 20)
            cls = L.TIPO.get(de)
            div = []
            aresta = (de, para)
            modelo = aresta in L.ARESTAS_SET or aresta in set(plc.ARESTAS_EMERGENCIA) or aresta == (0, 0)
            if not modelo:
                div.append("aresta fora do modelo")
            ok_t, desv_t, op_t, ambos_t = oraculo(de, a_ant) if de in L.TIPO and de not in plc.PASSOS_NUNCA_ATIVADOS else (None, None, None, None)
            causa = "?"
            if okm == 0 and para == 0 and de != 0:
                causa = "emergência"
                if aresta not in set(plc.ARESTAS_EMERGENCIA):
                    div.append("emergência sem aresta no modelo")
            elif de == 120:
                causa = "P120: botões (abstração conhecida)"
                ok_arestas = {(120, 130), (120, 15)}
                if aresta not in ok_arestas:
                    div.append(f"P120 → {para}")
                elif para == 130 and T is not None and d is not None and d < T - TOL:
                    div.append(f"P120 → 130 antes do timer ({d:.2f} s)")
                elif para == 15 and not (bic and a_ant == 1):
                    div.append("P120 → 15 sem BIC1 ou sem alarme")
            elif op:
                causa = "operador (BPC1)"
                if op_t is None or para != op_t[0]:
                    div.append(f"operador: programa vai a {para}, modelo prevê {op_t[0] if op_t else '—'}")
                if de not in (15,) and not (f_dep in plc.CODIGOS_INTERRUPCAO_OPERADOR):
                    div.append(f"operador: código de falha {f_dep} não é de interrupção")
                if op_t and op_t[1] == 1 and a_ant == 0 and not nova and de not in (15,):
                    div.append("operador: o programa não levantou falha nova (modelo levanta alarme)")
            elif de == 0:
                causa = "máquina OK"
                if not (para == 10 and okm == 1):
                    div.append(f"P0 → {para} com MAQUINA_OK={okm}")
            elif de in (10, 15, 120) and bic:
                causa = "confirmação (BIC1)"
                if ok_t is None or para != ok_t[0]:
                    div.append(f"BIC1: programa vai a {para}, modelo prevê {ok_t[0] if ok_t else '—'}")
                if T is not None and d is not None and d < T - TOL:
                    div.append(f"BIC1 antes do timer ({d:.2f} s < {T:g} s)")
            elif hab == 0:
                causa = "passo desabilitado (pulado)"
                if d is not None and d > 0.15:
                    div.append(f"passo desabilitado demorou {d:.2f} s")
                if ok_t is None or para != ok_t[0]:
                    div.append(f"desabilitado: vai a {para}, modelo prevê {ok_t[0] if ok_t else '—'}")
            else:
                if cls == L.COND:
                    causa = "condição (vazão parou / falha / timeout)"
                    permitido = {(85, False): ok_t, (100, True): desv_t, (85, True): ambos_t}
                    if (para, nova) not in permitido or (permitido[(para, nova)] is None):
                        div.append(f"P80 → {para} {'com' if nova else 'sem'} falha {f_dep}: o modelo só prevê 85 (sem ou com alarme) ou 100 com alarme")
                    if d is not None and d > T + TOL:
                        div.append(f"P80 passou do timeout ({d:.2f} s > {T:g} s)")
                    if nova and f_dep == 83 and d is not None and abs(d - T) > TOL:
                        div.append(f"timeout 83 fora de T ({d:.2f} s)")
                elif cls in (L.TESTE, L.FIXO):
                    causa = "fim do timer" + (" (falha)" if nova else "")
                    alvo = desv_t if nova else ok_t
                    if (de == 40 and a_ant):
                        alvo = ok_t
                    if de == 40 and nova and para in (100, 110) and (40, para) in L.ARESTAS_SET:
                        alvo = (para, 1)          # 100 ou 110 conforme a pressao ja estar baixa (abstracao: o modelo so tem 100)
                    if alvo is None or para != alvo[0]:
                        div.append(f"fim do timer: programa vai a {para}{' com falha ' + str(f_dep) if nova else ''}, modelo prevê {alvo[0] if alvo else '—'}")
                    if T is not None and d is not None and not (de == 40 and a_ant) and abs(d - T) > TOL:
                        div.append(f"permanência {d:.2f} s ≠ timer {T:g} s")
                    if alvo and alvo[1] == 1 and a_ant == 0 and not nova:
                        div.append("modelo levanta alarme, programa não")
                    if nova and alvo and alvo[1] == 0:
                        div.append("programa levanta falha, modelo não")
                elif de == 40 and a_ant:
                    causa = "abortando (espera a pressão cair)"
                elif cls == L.SEM_TIMER and de == 42:
                    causa = "liberação do vácuo"
                    if not duplo and d is not None and d > 0.2:
                        div.append(f"P42 demorou {d:.2f} s com circuito único (modelo: sem timer)")
                    if ok_t is None or para != ok_t[0]:
                        div.append(f"P42 → {para}, modelo prevê {ok_t[0] if ok_t else '—'}")
                else:
                    causa = "outra"
                    div.append(f"saída sem causa classificada: classe {L.NOME_TIPO.get(cls)}")
            # permanencia alem do timer sem causa (so para o que deveria sair no timer)
            if cls in (L.TESTE, L.FIXO) and T is not None and d is not None and hab and causa in ("operador (BPC1)", "emergência") and d > T + TOL and not (de == 40):
                div.append(f"permaneceu {d:.2f} s > timer {T:g} s antes da saída por {causa}")
            if aresta in L.ARESTAS_SET or aresta in set(plc.ARESTAS_EMERGENCIA):
                cobertos[(aresta, causa)] += 1
            linhas.append(dict(arq=nome, t=round(t, 2), de=de, para=para, causa=causa, classe=L.NOME_TIPO.get(cls, "—"), dwell=round(d, 2) if d is not None else "",
                               timer=T if T is not None else "", falha_ant=f_ant, falha=f_dep, nova=int(nova), duplo=int(duplo),
                               resultado="OK" if not div else "DIVERGE", motivo=" | ".join(div)))
    return linhas, cobertos, horas


def relatorio(linhas, cobertos, horas, n_logs, saida, csv_saida):
    os.makedirs(os.path.dirname(csv_saida), exist_ok=True)
    with open(csv_saida, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)
    tot = len(linhas)
    ndiv = sum(1 for x in linhas if x["resultado"] == "DIVERGE")
    out = ["# Conformidade programa do CLP × modelo (v20)\n",
           "Teste diferencial: o programa do CLP em C (tradução automática do fabricante, cabeçote A0) roda com estímulos aleatórios adaptativos "
           "(`conformidade/rand_driver.inc`) e cada troca de passo observada é conferida contra o modelo (`plc_model.py` + `liveness_clp.scan`). "
           "Direção: **traços do programa ⊆ modelo** (o modelo é a super-aproximação sobre a qual o ESBMC prova).\n",
           f"- Rodadas (sementes): **{n_logs}**; tempo simulado analisado: **{horas:.1f} h**; trocas de passo conferidas: **{tot}**.",
           f"- Conformes: **{tot - ndiv}** ({100 * (tot - ndiv) / tot:.2f} %); divergências: **{ndiv}**.\n"]
    por_causa = defaultdict(lambda: [0, 0])
    for x in linhas:
        por_causa[x["causa"]][0] += 1
        por_causa[x["causa"]][1] += x["resultado"] == "DIVERGE"
    out += ["## 1. Por causa da troca\n", "| Causa | Trocas | Divergências |", "|---|---:|---:|"]
    for k, (n, d) in sorted(por_causa.items(), key=lambda kv: -kv[1][0]):
        out.append(f"| {k} | {n} | {d} |")
    out += ["", "## 2. Por passo de origem\n", "| Passo | Classe no modelo | Trocas | Divergências |", "|---|---|---:|---:|"]
    por_p = defaultdict(lambda: [0, 0, ""])
    for x in linhas:
        por_p[x["de"]][0] += 1
        por_p[x["de"]][1] += x["resultado"] == "DIVERGE"
        por_p[x["de"]][2] = x["classe"]
    for p in sorted(por_p):
        out.append(f"| P{p} | {por_p[p][2]} | {por_p[p][0]} | {por_p[p][1]} |")
    # divergencias distintas
    out += ["", "## 3. Divergências distintas\n"]
    grupos = defaultdict(list)
    for x in linhas:
        if x["resultado"] == "DIVERGE":
            for m in x["motivo"].split(" | "):
                chave = re.sub(r"\d+\.\d+ s", "x s", f"P{x['de']}→P{x['para']}: {m}")
                grupos[chave].append(x)
    if not grupos:
        out.append("*Nenhuma divergência.*")
    else:
        out += ["| # | Divergência | Ocorrências | Exemplo (rodada, t) |", "|---:|---|---:|---|"]
        for i, (k, v) in enumerate(sorted(grupos.items(), key=lambda kv: -len(kv[1])), 1):
            out.append(f"| {i} | {k} | {len(v)} | {v[0]['arq']}, t = {v[0]['t']} s |")
    # cobertura
    mod = sorted(set(L.ARESTAS_SET) | set(plc.ARESTAS_EMERGENCIA))
    vistos = {a for (a, _c) in cobertos}
    out += ["", "## 4. Cobertura das arestas do modelo\n",
            f"Arestas do modelo (frontal, com emergência): **{len(mod)}**; exercitadas pelo programa: **{len([a for a in mod if a in vistos])}** "
            f"({100 * len([a for a in mod if a in vistos]) / len(mod):.0f} %).\n"]
    falt = [a for a in mod if a not in vistos]
    out.append("Não exercitadas: " + (", ".join(f"{a}→{b}" for a, b in falt) if falt else "nenhuma") + ".\n")
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    return tot, ndiv, grupos, falt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--scripts", default=os.path.join(AQUI, "scripts"))
    ap.add_argument("--saida", default=os.path.join(RAIZ, "docs", "conformidade_programa_modelo.md"))
    ap.add_argument("--csv", default=os.path.join(RAIZ, "resultados", "conformidade_clp.csv"))
    a = ap.parse_args()
    linhas, cob, horas = analisa(a.logs, a.scripts)
    n_logs = len(glob.glob(os.path.join(a.logs, "conf_*.csv")) + glob.glob(os.path.join(a.logs, "cob_*.csv")))
    if not linhas:
        sys.exit("nenhuma troca de passo nos logs")
    tot, ndiv, grupos, falt = relatorio(linhas, cob, horas, n_logs, a.saida, a.csv)
    print(f"trocas: {tot}; divergencias: {ndiv}; tipos distintos: {len(grupos)}; arestas nao exercitadas: {len(falt)}")
    for k, v in sorted(grupos.items(), key=lambda kv: -len(kv[1]))[:15]:
        print(f"  {len(v):5d}  {k}")
    print("gravado:", a.saida)


if __name__ == "__main__":
    main()
