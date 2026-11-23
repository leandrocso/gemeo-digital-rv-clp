# -*- coding: utf-8 -*-
"""
analise_por_receita.py -- ciclos por receita do banco e desempenho do MESMO monitor, sem nenhuma alteracao do codigo
(nucleo, condicoes, rotulagem), em mais de uma receita. A unica coisa que muda de receita para receita sao os dados
que o monitor ja le do banco: limiares e fases ativas de cada revisao (tab_receita_parametros) e o limite de phi9, que
e recalibrado com os ciclos sem falha da propria receita (p99 x 1,10).

Reaproveita analise_dumps.py (mesma regra de TP/FN/FP/TN, paradas do operador e rotulagem cruzada).

Uso:
    python analise_por_receita.py --sql "dump_sintetico.sql" [--receitas 13 39]
Saida: tela e analise_por_receita_resultado.txt
Limite conhecido: a validacao com dado real so exerce janelas, perda, phi9 e rotulos; o banco nao guarda passo/tempo por
fase, entao phi6/phi10 (transicoes) nao sao exercidas aqui. Rotulos = decisao do CLP (concordancia, nao verdade fisica).
"""
from __future__ import annotations

import argparse
import collections

import analise_dumps as A
import receita_sql
import validar_dados_reais as V
from sql_dump_reader import DumpFile

NOMES_CIRC = {"1": "dianteiro", "2": "traseiro", "3": "embreagem"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--receitas", nargs="*", default=["13", "39"])
    args = ap.parse_args()
    linhas = []

    def w(s=""):
        print(s)
        linhas.append(s)

    dump = DumpFile(args.sql)
    falhas = V.carregar_tabela_falhas(dump)
    ok, niv = V.descobrir_codigos_por_processo(falhas)
    rec = {r[0]: r for r in dump.ler_tabela("tab_receita")}
    res = dump.ler_tabela("tab_resultados")
    par = dump.ler_tabela("tab_receita_parametros")
    rev = collections.Counter(p[1] for p in par)

    # 1) ciclos por receita (todos os processos)
    S = collections.defaultdict(lambda: dict(c=collections.Counter(), dts=[]))
    for r in res:
        S[r[3]]["c"][r[2]] += 1
        S[r[3]]["dts"].append(r[11])
    w(f"## Ciclos por receita ({args.sql})")
    w(f"{'ID':>3} {'NOME':16s} {'TOTAL':>6} {'CIRC1':>6} {'CIRC2':>6} {'CIRC3':>6} {'REVISOES':>8} {'PRIMEIRO':>10} {'ULTIMO':>10}")
    for rid, s in sorted(S.items(), key=lambda kv: -sum(kv[1]["c"].values())):
        nome = rec[rid][1] if rid in rec else "(sem receita)"
        w(f"{int(rid):3d} {nome[:16]:16s} {sum(s['c'].values()):6d} {s['c']['1']:6d} {s['c']['2']:6d} {s['c']['3']:6d} "
          f"{rev.get(rid, 0):8d} {min(s['dts'])[:10]:>10} {max(s['dts'])[:10]:>10}")
    w(f"total {sum(sum(s['c'].values()) for s in S.values())} ciclos; {len(S)} receitas com ciclos de {len(rec)} cadastradas")

    # 2) desempenho do monitor, circuitos 1 e 2, por receita
    for rid in args.receitas:
        linhas_r = [r for r in res if r[3] == rid and r[2] in ("1", "2")]
        idx = receita_sql.construir_indice_receita_parametros(dump, id_receita=int(rid))
        D = dict(dump=dump, falhas=falhas, codigo_ok=ok, cod_niv=niv, idx=idx, linhas=linhas_r)
        out, cal = A.avaliar_tudo(D)
        tp, fn, fp, tn = A.conta(out, lambda f: True, False)
        stops = sum(c["stop"] and not c["cross"] for c in out)
        cross = sum(c["cross"] for c in out)
        w(f"\n## Receita {rid} ({rec[rid][1]}): monitor sem alteracao, circuitos 1 e 2")
        w(f"ciclos {len(out)} ({dict(collections.Counter(NOMES_CIRC[c['proc']] for c in out))}); revisoes {len(idx)}; "
          f"periodo {min(c['dt'] for c in out)[:10]} a {max(c['dt'] for c in out)[:10]}")
        w(f"TP {tp}  FN {fn}  FP {fp}  TN {tn}  | paradas do operador {stops}  rotulagem cruzada {cross}  | avaliados {tp+fn+fp+tn}")
        for lab, k, n in (("deteccao", tp, tp + fn), ("falso positivo", fp, fp + tn), ("precisao", tp, tp + fp)):
            lo, hi = A.wilson(k, n)
            w(f"{lab}: {k}/{n} = {100*k/n:.2f}%  IC95 Wilson [{100*lo:.2f}; {100*hi:.2f}]")
        w("phi9 (p99 x 1,10): " + ", ".join(f"{NOMES_CIRC[k]} {v[0]:.1f} s (n={v[1][0]})" for k, v in sorted(cal.items())))
        for lab, t in (("B todas as condicoes, paradas contam", A.conta(out, lambda f: True, True)),
                       ("C = monitor completo, paradas a parte", A.conta(out, lambda f: True, False)),
                       ("D C sem phi9", A.conta(out, lambda f: f != "phi5", False))):
            a, b, c_, d = t
            w(f"ablacao {lab}: TP {a} FN {b} FP {c_} TN {d}  deteccao {100*a/(a+b):.1f}%")
        fps = [c for c in out if (not c["falha"]) and c["flags"]]
        so9 = sum(1 for c in fps if c["flags"] == {"phi5"})
        w(f"FP {len(fps)}: so phi9 (inclui os de PV=0,00) {so9}; demais (janelas/perda) {len(fps)-so9}")
        c83 = [c for c in out if c["falha"] and not c["cross"] and falhas.get(c["idf"], {}).get("codigo") == 83]
        w(f"falhas 'carga - tempo excedido' (codigo 83): {len(c83)}, sinalizadas {sum(bool(c['flags']) for c in c83)}")
        fn_ids = [c["id"] for c in out if c["falha"] and not c["cross"] and not c["stop"] and not c["flags"]]
        w(f"IDs dos FN: {fn_ids}")
        pvs = [v for c in out for v in V.parse_valores_pv(c["valores"]).values()]
        tts = [c["tt"] for c in out]
        w(f"faixas observadas: PV {min(pvs)} a {max(pvs)} mbar; TEMPOTESTE {min(tts):.0f} a {max(tts):.0f} s "
          f"(provas assumem PV -50..3000, TEMPOTESTE -1200..4000)")
    with open("analise_por_receita_resultado.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")


if __name__ == "__main__":
    main()
