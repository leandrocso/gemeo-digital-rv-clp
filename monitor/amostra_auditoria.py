# -*- coding: utf-8 -*-
"""
amostra_auditoria.py -- item 6 (v19): planilha de auditoria humana dos ciclos em que o monitor e o controlador DISCORDAM.

Universo = as discordancias da Tabela III do artigo: FN (o CLP reprovou e o monitor aprovou) e FP (o monitor alarmou e o CLP aprovou), sem as paradas
do operador e sem a rotulagem cruzada. Os 3 ciclos de TEMPOTESTE = -1 s (DADO_INVALIDO, alarmados) entram porque a Tabela III os conta como FP.
Se o universo tem no maximo `--n` ciclos, a planilha e um CENSO (todos entram); acima disso, amostra estratificada por
(condicao que disparou x circuito x ano), alocacao proporcional com pelo menos 1 ciclo por estrato, semente fixa.

Saidas (em resultados/auditoria/):
  amostra_auditoria.csv        para os AVALIADORES: id_amostra (embaralhado), ciclo, circuito, data (sem hora: nao identifica turno), revisao da receita, condicoes
                               disparadas, valores de processo por fase, limites da revisao, rotulo do controlador, TEMPOTESTE e limite de phi9;
                               colunas VAZIAS classe_A, classe_B, comentario. Sem operador, sem turno, sem produto (VIN).
  amostra_auditoria_gabarito.csv  NAO enviar aos avaliadores: estrato e categoria automatica (FN / FP / ABORTADO_REGISTRADO_APROVADO / DADO_INVALIDO).
Classes permitidas: falso_alarme | aborto_real | dado_invalido | ambiguo. Este script NAO preenche classes.

Uso:  python amostra_auditoria.py --sql dump_sintetico.sql [--n 100] [--semente 20261105] [--saida resultados]
"""
from __future__ import annotations

import argparse
import collections
import csv
import math
import os
import random

import analise_dumps as A
import receita_sql
import validar_dados_reais as V

CLASSES = ("falso_alarme", "aborto_real", "dado_invalido", "ambiguo")
FASES = ("P20", "P30", "P50", "P60", "P80", "P90")


def estrato_condicao(c, alarme):
    if not alarme:
        return "FN"
    if c["flags"] == {"phi5"}:
        return "so_phi9"
    if "phi5" in c["flags"]:
        return "phi9+valor"
    return "valor/perda/rotulo"


def descreve_limites(par):
    out = []
    for fase in FASES:
        info = par.get(fase) or {}
        if not info.get("ativo"):
            continue
        if "min" in info and "max" in info:
            out.append(f"{fase}=[{info['min']:g};{info['max']:g})")
        elif "target" in info:
            out.append(f"{fase}<={info['target']:g}")
    return " ".join(out)


def universo(D):
    ciclos, cal = A.avaliar_tudo(D)
    lim9 = {p: v[0] for p, v in cal.items()}
    out = []
    for c in ciclos:
        if c["cross"] or c["stop"]:
            continue
        alarme = bool(c["flags"])
        if c["falha"] and not alarme:
            cat = "FN"
        elif (not c["falha"]) and alarme:
            cat = "DADO_INVALIDO" if c["invalido"] else ("ABORTADO_REGISTRADO_APROVADO" if c["abortado"] else "FP")
        else:
            continue
        out.append((c, cat))
    return out, lim9


def amostrar(pop, n, semente):
    if len(pop) <= n:
        return list(pop), "censo"
    rng = random.Random(semente)
    est = collections.defaultdict(list)
    for item in pop:
        c = item[0]
        est[(estrato_condicao(c, bool(c["flags"])), c["proc"], c["dt"][:4])].append(item)
    alvo = {k: max(1, round(n * len(v) / len(pop))) for k, v in est.items()}
    while sum(alvo.values()) > n:                                 # ajusta o arredondamento tirando do maior estrato
        k = max(alvo, key=lambda x: alvo[x] if alvo[x] > 1 else -1)
        alvo[k] -= 1
    while sum(alvo.values()) < n:
        k = max(est, key=lambda x: len(est[x]) - alvo[x])
        if len(est[k]) <= alvo[k]:
            break
        alvo[k] += 1
    sel = []
    for k, v in est.items():
        sel += rng.sample(v, min(alvo[k], len(v)))
    return sel, "estratificada"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--semente", type=int, default=20261105)
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    D = A.carregar(args.sql, args.id_receita)
    pop, lim9 = universo(D)
    sel, modo = amostrar(pop, args.n, args.semente)
    rng = random.Random(args.semente)
    rng.shuffle(sel)
    pasta = os.path.join(args.saida, "auditoria")
    os.makedirs(pasta, exist_ok=True)
    cab = (["id_amostra", "ID_RESULTADO", "circuito", "data", "revisao_ID_PARAMETRO", "condicoes_disparadas"] + [f"{f}_PV" for f in FASES]
           + ["limites_da_revisao", "rotulo_do_controlador", "TEMPOTESTE_s", "limite_phi9_s", "classe_A", "classe_B", "comentario"])
    with open(os.path.join(pasta, "amostra_auditoria.csv"), "w", encoding="utf-8-sig", newline="") as fa, \
            open(os.path.join(pasta, "amostra_auditoria_gabarito.csv"), "w", encoding="utf-8", newline="") as fg:
        wa, wg = csv.writer(fa, delimiter=";"), csv.writer(fg, delimiter=";")
        wa.writerow(cab)
        wg.writerow(["id_amostra", "ID_RESULTADO", "categoria_automatica", "estrato"])
        for k, (c, cat) in enumerate(sel, 1):
            pv = V.parse_valores_pv(c["valores"])
            fd = D["falhas"].get(c["idf"], {})
            rotulo = f"{c['idf']} {fd.get('DESCRICAO', fd.get('descricao', ''))}".strip()
            conds = ", ".join(sorted(c["flags"])) or "(nenhuma: o monitor aprovou)"
            ida = f"A{k:03d}"
            wa.writerow([ida, c["id"], {"1": "dianteiro", "2": "traseiro"}[c["proc"]], c["dt"][:10], c["par"], conds]
                        + [("" if f not in pv else f"{pv[f]:.2f}".replace(".", ",")) for f in FASES]
                        + [descreve_limites(c["par_d"]), rotulo, f"{c['tt']:.0f}", f"{lim9[c['proc']]:.1f}".replace(".", ","), "", "", ""])
            wg.writerow([ida, c["id"], cat, f"{estrato_condicao(c, bool(c['flags']))}|{c['proc']}|{c['dt'][:4]}"])
    cont = collections.Counter(cat for _c, cat in sel)
    print(f"universo de discordancias: {len(pop)} ciclos; modo: {modo}; planilha: {len(sel)} ciclos; categorias: {dict(cont)}")
    print("->", os.path.join(pasta, "amostra_auditoria.csv"), "(para os avaliadores) e amostra_auditoria_gabarito.csv (NAO enviar)")
    if len(pop) < args.n:
        print(f"AVISO: o universo ({len(pop)}) e menor que --n ({args.n}); a planilha e o censo, nao uma amostra.")


if __name__ == "__main__":
    main()
