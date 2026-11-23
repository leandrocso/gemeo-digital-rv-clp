# -*- coding: utf-8 -*-
"""
importa_log_passo.py -- item 11: importa um LOG DE PASSOS fornecido pelo fabricante (A0_PASSO / A1_PASSO com horario) e o converte em eventos `Evento(t, tipo, valor, passo)`
do online_monitor.py, para rodar phi8 e phi10 contra a maquina.

O formato real do log do fabricante NAO e conhecido (nenhum exemplo foi recebido). Por isso o importador e TOLERANTE e declara o que assume:
  - texto delimitado (`;`, `,`, tabulacao ou `|`; detectado), com cabecalho; colunas reconhecidas por nome (sem acento e sem distinguir maiusculas):
      horario:  timestamp, datahora, data_hora, hora, time, t, dh
      passo:    passo, step, a0_passo, a1_passo, pc_passo_1, pc_passo_2, a0_cab_passo
      status (opcional): status, pc_status_1, a0_status       falha (opcional): falha, falha_processo, a0_falha_processo
  - horario em ISO 8601 (`2026-11-04T10:15:30.250`, com ou sem T) ou `dd/mm/aaaa hh:mm:ss[,mmm]`; ou numero (segundos).
  - uma linha por LEITURA ou por MUDANCA; so as mudancas viram eventos (valores repetidos sao ignorados).
  Se o arquivo real tiver outro formato, ajuste `ALIAS_*` e `parse_horario` -- o resto nao muda.

Saida: CSV (;) `t;tipo;valor;passo` com t em segundos desde a primeira linha, o mesmo que `adaptador_db62.py` grava, e (com --avaliar) o resumo do MonitorOnline.
Uso:  python importa_log_passo.py --log log_fabricante.csv --circuito frontal --saida eventos.csv [--avaliar]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from datetime import datetime

ALIAS_T = ("timestamp", "datahora", "data_hora", "hora", "time", "t", "dh", "data/hora")
ALIAS_PASSO = ("passo", "step", "a0_passo", "a1_passo", "pc_passo_1", "pc_passo_2", "a0_cab_passo")
ALIAS_STATUS = ("status", "pc_status_1", "pc_status_2", "a0_status", "a1_status")
ALIAS_FALHA = ("falha", "falha_processo", "a0_falha_processo", "a1_falha_processo")


def _norm(s):
    s = unicodedata.normalize("NFKD", s.strip().lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", "_", s)


def parse_horario(txt: str) -> float:
    """-> segundos (float) em um eixo qualquer; so as diferencas importam."""
    txt = txt.strip()
    try:
        return float(txt.replace(",", "."))
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y %H:%M:%S,%f", "%d/%m/%Y %H:%M:%S.%f", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(txt, fmt).timestamp()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(txt.replace(",", ".")).timestamp()
    except ValueError as e:
        raise ValueError(f"horario nao reconhecido: {txt!r}") from e


def _acha(cabecalho, aliases):
    n = [_norm(c) for c in cabecalho]
    for a in aliases:
        if _norm(a) in n:
            return n.index(_norm(a))
    return None


def importa(caminho: str):
    """-> lista de (t, tipo, valor) ordenada; tipo em {passo, status, falha}; t em segundos desde a primeira linha."""
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        amostra = f.read(4096)
        f.seek(0)
        delim = max(";,\t|", key=amostra.count)
        linhas = list(csv.reader(f, delimiter=delim))
    if not linhas:
        raise ValueError("arquivo vazio")
    cab, dados = linhas[0], [l for l in linhas[1:] if l and any(c.strip() for c in l)]
    it, ip = _acha(cab, ALIAS_T), _acha(cab, ALIAS_PASSO)
    if it is None or ip is None:
        raise ValueError(f"colunas de horario e de passo nao encontradas no cabecalho {cab}")
    cols = {"passo": ip, "status": _acha(cab, ALIAS_STATUS), "falha": _acha(cab, ALIAS_FALHA)}
    ev, ultimo, t0 = [], {}, None
    for l in dados:
        t = parse_horario(l[it])
        t0 = t if t0 is None else t0
        for tipo, i in cols.items():
            if i is None or i >= len(l) or not l[i].strip():
                continue
            v = int(float(l[i].replace(",", ".")))
            if ultimo.get(tipo) != v:
                ultimo[tipo] = v
                ev.append((round(t - t0, 3), tipo, v))
    return sorted(ev, key=lambda e: e[0])


def grava_csv(eventos, saida):
    with open(saida, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["t", "tipo", "valor", "passo"])
        for t, tipo, v in eventos:
            wr.writerow([f"{t:.3f}", tipo, v, ""])


def para_eventos(eventos):
    import online_monitor as om
    return [om.Evento(t, tipo, float(v)) for t, tipo, v in eventos]


def avalia(eventos, circuito, tick=0.5):
    """Roda o MonitorOnline sobre os eventos (mesma convencao de main_online.roda). Devolve (monitor, violacoes)."""
    import online_monitor as om
    import plc_model as plc
    par = om.parametros_da_config(circuito)
    mon = om.MonitorOnline(circuito, par, t_ciclo_max=plc.t_ciclo_max_analitico(par))
    agora = 0.0
    evs = para_eventos(eventos)
    for ev in evs:
        while agora + tick < ev.t:
            agora += tick
            mon.tick(agora)
        agora = max(agora, ev.t)
        mon.evento(ev)
    mon.encerra(agora)
    viol = [v for c in mon.ciclos for v in c.violacoes] + list(mon.violacoes)
    return mon, viol


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", required=True)
    ap.add_argument("--circuito", choices=("frontal", "traseira"), default="frontal")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--avaliar", action="store_true")
    a = ap.parse_args()
    ev = importa(a.log)
    grava_csv(ev, a.saida)
    print(f"{len(ev)} eventos -> {a.saida}")
    if a.avaliar:
        mon, viol = avalia(ev, a.circuito)
        print(f"{len(mon.ciclos)} ciclo(s); violacoes: {sorted({v.prop for v in viol}) or 'nenhuma'}")


if __name__ == "__main__":
    sys.exit(main())
