# -*- coding: utf-8 -*-
"""
analise_dumps.py -- analise estatistica e comparativa dos dumps do banco dump_sintetico.sql (receita 13 "Recipe A"),
usando o MESMO nucleo e os MESMOS leitores do monitor (nao reimplementa nenhuma regra).

Produz os numeros do artigo que NAO saem direto de validar_dados_reais.py / validar_modelo_clp.py:
  - TP/FN/FP/TN, IC de Wilson (deteccao, FP, precisao);
  - ablacao A-D (A: janelas+phi7+phi9; B: +perda maxima; C: paradas do operador a parte; D: C sem phi9);
  - origem dos falsos positivos (so phi9 / PV = 0,00 / janelas com valor nao nulo);
  - divisao temporal da calibracao de phi9 (primeira metade por data) e FP total fora da amostra;
  - evidencia das fronteiras (falhas de "valor maximo atingido" com PV = MAX, "minimo nao atingido" com PV = MIN);
  - Tabela VI (residuo do modelo do CLP), agrupada por fase;
  - comparacao entre dois dumps (ciclos novos, alterados, revisoes novas, TEMPOTESTE negativos, faixas de PV/TEMPOTESTE).

Uso:
    python analise_dumps.py --novo "dump_sintetico.sql" [--velho "dump_sintetico.sql"]
Rode a partir da pasta do projeto (importa monitor_core, sql_dump_reader, receita_sql, validar_dados_reais).
"""
from __future__ import annotations

import argparse
import collections
import math
import statistics

import receita_sql
import validar_dados_reais as V
import validar_modelo_clp as M
from sql_dump_reader import DumpFile

COLS = ["ID_RESULTADO", "ID_PRODUTO", "ID_PROCESSO", "ID_RECEITA", "ID_PARAMETRO", "ID_OPERADOR", "ID_FALHA",
        "VALORES", "STATUS", "MODO_OPERACAO", "TEMPOTESTE", "DATAHORATESTE", "CFV"]
GRUPOS_VI = {"Falha em P20/P30": (20, 21, 30, 31), "Falha em P50": (50, 51), "Falha em P60": (60, 61),
             "Falha em P80": (80, 81, 82, 83), "Falha em P90": (90, 91)}


def wilson(k, n, z=1.959964):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def carregar(path, id_receita="13"):
    id_receita = str(id_receita)
    dump = DumpFile(path)
    falhas = V.carregar_tabela_falhas(dump)
    codigo_ok, cod_niv = V.descobrir_codigos_por_processo(falhas)
    idx = receita_sql.construir_indice_receita_parametros(dump, id_receita=int(id_receita))
    linhas = dump.ler_tabela("tab_resultados", filtro=lambda c: c[3] == id_receita and c[2] in ("1", "2"))
    return dict(dump=dump, falhas=falhas, codigo_ok=codigo_ok, cod_niv=cod_niv, idx=idx, linhas=linhas, id_receita=id_receita, caminho=path)


FAIXA_PV = (-50.0, 3000.0)          # faixas assumidas nas provas do ESBMC
FAIXA_TEMPOTESTE = (-1200.0, 4000.0)


def data_de_corte(D, fracao=0.5):
    """Data (AAAA-MM-DD) que separa projeto (anterior) de teste (a partir dela): a data do ciclo na posicao `fracao` de TODOS os
    ciclos ordenados (mesma regra da divisao temporal do artigo: fracao 0,5 -> mediana)."""
    datas = sorted(r[11] for r in D["linhas"])
    return datas[int(len(datas) * fracao)][:10]


def calibrar_phi9(D, corte=None, pct=0.99, fator=1.10):
    """T_ciclo_max por circuito = percentil `pct` do TEMPOTESTE dos ciclos sem falha x `fator` (mesma conta de
    validar_dados_reais.calcular_calibracao_phi5, que usa pct=0,99 e fator=1,10). Com `corte`, usa SO os ciclos anteriores a ele."""
    amostras = {}
    for r in D["linhas"]:
        if corte is not None and r[11][:10] >= corte:
            continue
        if r[6] != D["codigo_ok"].get(r[2]):
            continue
        amostras.setdefault(r[2], []).append(float(r[10]))
    out = {}
    for proc, vals in amostras.items():
        vals.sort()
        n = len(vals)
        p = vals[int(round(pct * (n - 1)))]
        out[proc] = (p * fator, (n, vals[0], vals[int(round(0.5 * (n - 1)))], vals[int(round(0.9 * (n - 1)))],
                                  vals[int(round(0.95 * (n - 1)))], p, vals[-1]))
    return out


def limiar_tempo_baixo(D, corte=None, pct=0.01):
    """TEMPOTESTE 'muito baixo' por circuito: percentil `pct` (1% por omissao) dos ciclos sem falha anteriores ao corte."""
    amostras = {}
    for r in D["linhas"]:
        if (corte is not None and r[11][:10] >= corte) or r[6] != D["codigo_ok"].get(r[2]):
            continue
        amostras.setdefault(r[2], []).append(float(r[10]))
    return {p: sorted(v)[int(round(pct * (len(v) - 1)))] for p, v in amostras.items()}


def avaliar_tudo(D, corte=None, pct=0.99, fator=1.10, pct_tempo_baixo=0.01):
    """Avalia todos os ciclos. Sem `corte`, a calibracao de phi9 usa todos os ciclos (comportamento do artigo v17). Com `corte`
    (AAAA-MM-DD), usa so os ciclos anteriores; as metricas por conjunto sao separadas depois, com `c["conjunto"]`
    ('projeto' < corte <= 'teste'). Campos extras de cada ciclo: invalido (TEMPOTESTE < 0 ou fora das faixas das provas),
    abortado (sem falha, algum PV de janela = 0,00 com MIN > 0 e TEMPOTESTE <= percentil baixo do circuito)."""
    cal = calibrar_phi9(D, corte, pct, fator)
    baixo = limiar_tempo_baixo(D, corte, pct_tempo_baixo)
    out = []
    for campos in D["linhas"]:
        row = dict(zip(COLS, campos))
        proc = row["ID_PROCESSO"]
        par = receita_sql.carregar_limiares(D["idx"], row["ID_PARAMETRO"])
        if par is None:
            continue
        res = V.avaliar_ciclo_real(row["VALORES"], row["ID_FALHA"], float(row["TEMPOTESTE"]), par, D["cod_niv"][proc], cal[proc][0])
        falhou = row["ID_FALHA"] != D["codigo_ok"][proc]
        cross = falhou and any(row["ID_FALHA"] == c for p, c in D["codigo_ok"].items() if p != proc)
        stop = falhou and V.eh_interrupcao(D["falhas"].get(row["ID_FALHA"], {}))
        tt = float(row["TEMPOTESTE"])
        pv = V.parse_valores_pv(row["VALORES"])
        invalido = (tt < 0 or not (FAIXA_TEMPOTESTE[0] <= tt <= FAIXA_TEMPOTESTE[1])
                    or any(not (FAIXA_PV[0] <= v <= FAIXA_PV[1]) for v in pv.values()))
        zero_em_janela = any(abs(pv.get(f, 1.0)) < 0.005 and par[f]["min"] > 0 for f in receita_sql.fases_com_janela(par) if f in pv)
        abortado = (not falhou) and zero_em_janela and tt <= max(0.0, baixo.get(proc, 0.0))
        out.append(dict(id=int(row["ID_RESULTADO"]), proc=proc, falha=falhou, cross=cross, stop=stop,
                        flags={k for k, (v, _) in res.items() if v is True}, res=res, tt=tt,
                        dt=row["DATAHORATESTE"], idf=row["ID_FALHA"], par=row["ID_PARAMETRO"], valores=row["VALORES"], par_d=par,
                        invalido=invalido, abortado=abortado,
                        conjunto=("teste" if corte is not None and row["DATAHORATESTE"][:10] >= corte else "projeto" if corte is not None else "todos")))
    return out, cal


def conta(out, ligada, stops_positivos):
    tp = fn = fp = tn = 0
    for c in out:
        if c["cross"] or (c["stop"] and not stops_positivos):
            continue
        det = any(ligada(f) for f in c["flags"])
        if c["falha"]:
            tp += det
            fn += not det
        else:
            fp += det
            tn += not det
    return tp, fn, fp, tn


def relatorio(nome, D, out, cal, w):
    w(f"\n################ {nome} ################")
    w(f"ciclos lidos {len(D['linhas'])}; revisoes da receita {len(D['idx'])}; periodo {min(c['dt'] for c in out)} a {max(c['dt'] for c in out)}")
    w("por ano: " + str(dict(sorted(collections.Counter(c['dt'][:4] for c in out).items()))))
    w("por circuito: " + str(dict(collections.Counter(c['proc'] for c in out))))
    tp, fn, fp, tn = conta(out, lambda f: True, False)
    stops = sum(c["stop"] and not c["cross"] for c in out)
    cross = sum(c["cross"] for c in out)
    w(f"TP {tp}  FN {fn}  FP {fp}  TN {tn}  | paradas do operador {stops}  rotulagem cruzada {cross}  | avaliados {tp+fn+fp+tn}")
    w(f"falhas totais (violacoes + paradas + rotulagem): {tp+fn+stops+cross}")
    for lab, k, n in (("deteccao", tp, tp + fn), ("falso positivo", fp, fp + tn), ("precisao", tp, tp + fp)):
        lo, hi = wilson(k, n)
        w(f"{lab}: {k}/{n} = {100*k/n:.2f}%  IC95 Wilson [{100*lo:.2f}; {100*hi:.2f}]")
    w("calibracao phi9 (p99 x 1,10): " + str({('dianteiro' if k == '1' else 'traseiro'): (round(v[0], 1), v[1][0]) for k, v in sorted(cal.items())}))
    # ablacao
    for lab, t in (("A janelas+phi7+phi9 (paradas contam)", conta(out, lambda f: not f.startswith("perda_"), True)),
                   ("B A + perda maxima (paradas contam)", conta(out, lambda f: True, True)),
                   ("C B com paradas a parte", conta(out, lambda f: True, False)),
                   ("D C sem phi9", conta(out, lambda f: f != "phi5", False))):
        a, b, c_, d = t
        w(f"ablacao {lab}: TP {a} FN {b} FP {c_} TN {d}  deteccao {100*a/(a+b):.1f}%  (positivos {a+b})")
    # origem dos FP
    fps = [c for c in out if (not c["falha"]) and c["flags"]]
    so_phi9 = [c for c in fps if c["flags"] == {"phi5"}]
    # mesma regra de validar_dados_reais.py: FP cujas janelas violadas tem TODAS PV = 0,00
    zero = []
    for c in fps:
        pv = V.parse_valores_pv(c["valores"])
        fases = [{"phi1": "P80", "phi3": "P50"}.get(k, k.replace("janela_", "").replace("perda_", ""))
                 for k, (v, _) in c["res"].items() if v and k not in ("phi2", "phi5")]
        if fases and all(pv.get(f) == 0.0 for f in fases):
            zero.append(c)
    zero_ids = {c["id"] for c in zero}
    so_phi9 = [c for c in so_phi9 if c["id"] not in zero_ids]
    w(f"FP: {len(fps)}  | janela com PV = 0,00 (regra do relatorio): {len(zero)}  | so phi9: {len(so_phi9)}  | janelas com valor != 0: {len(fps)-len(zero)-len(so_phi9)}")
    # paradas sinalizadas
    st = [c for c in out if c["stop"]]
    w(f"paradas sinalizadas por alguma condicao: {sum(bool(c['flags']) for c in st)} de {len(st)}")
    # divisao temporal de phi9
    alldt = sorted(c["dt"] for c in out)
    cut = alldt[len(alldt) // 2][:10]
    w(f"divisao temporal de phi9: corte (mediana de todos os ciclos) = {cut}")
    for proc in ("1", "2"):
        ok = [c for c in out if c["proc"] == proc and not c["falha"]]
        first = sorted(c["tt"] for c in ok if c["dt"][:10] < cut)
        lim = first[int(round(0.99 * (len(first) - 1)))] * 1.10
        fora = [c for c in ok if c["dt"][:10] >= cut]
        limtot = cal[proc][0]
        w(f"  {'dianteiro' if proc == '1' else 'traseiro'}: limite da 1a metade {lim:.1f} (limite total {limtot:.1f}); "
          f"FP de phi9 fora da amostra {100*sum(c['tt'] > lim for c in fora)/len(fora):.2f}% (n={len(fora)}); "
          f"dentro (limite total, todos os bons) {100*sum(c['tt'] > limtot for c in ok)/len(ok):.2f}% (n={len(ok)})")
    seg = [c for c in out if c["dt"][:10] >= cut and not c["falha"]]
    fp2 = sum(1 for c in seg if c["flags"])
    w(f"  FP total (todas as condicoes) na 2a metade: {fp2} de {len(seg)} = {100*fp2/len(seg):.2f}%  (conjunto todo: {100*fp/(fp+tn):.2f}%)")
    # fronteiras
    mx_tot = mx_eq = mn_tot = mn_eq = 0
    for c in out:
        if not c["falha"] or c["cross"]:
            continue
        info = D["falhas"].get(c["idf"], {})
        d = info.get("descricao", "").upper()
        cod = info.get("codigo")
        fase = {20: "P20", 50: "P50", 70: "P70", 80: "P80", 90: "P90"}.get((cod // 10) * 10 if cod is not None else None)
        tipo = "MAX" if "MAXIMO" in d else "MIN" if "MINIMO" in d else None
        if tipo is None or fase is None:
            continue
        pv = V.parse_valores_pv(c["valores"])
        if fase not in pv or fase not in c["par_d"]:
            mx_tot += tipo == "MAX"
            mn_tot += tipo == "MIN"
            continue
        lim = c["par_d"][fase]
        if tipo == "MAX":
            mx_tot += 1
            mx_eq += abs(pv[fase] - lim["max"]) < 1e-9
        else:
            mn_tot += 1
            mn_eq += abs(pv[fase] - lim["min"]) < 1e-9
    w(f"fronteira: falhas de 'valor maximo atingido' {mx_tot}, com PV = MAX: {mx_eq} ({100*mx_eq/mx_tot:.1f}%); "
      f"'minimo nao atingido' {mn_tot}, com PV = MIN: {mn_eq}")
    c61 = [c for c in out if c["falha"] and not c["cross"] and D["falhas"].get(c["idf"], {}).get("codigo") == 61]
    w(f"codigo 61 (vacuo): {len(c61)}; violam perda_P60: {sum('perda_P60' in c['flags'] for c in c61)}; "
      f"ciclos sem falha que violam alguma perda: {sum(1 for c in out if (not c['falha']) and any(f.startswith('perda_') for f in c['flags']))}")
    # faixas e negativos
    pvs = [v for c in out for v in V.parse_valores_pv(c["valores"]).values()]
    w(f"faixas observadas: PV {min(pvs)} a {max(pvs)} mbar; TEMPOTESTE {min(c['tt'] for c in out)} a {max(c['tt'] for c in out)} s")
    w("TEMPOTESTE negativos: " + str(sorted((c["tt"], c["id"], c["dt"][:10], c["proc"], bool(c["flags"])) for c in out if c["tt"] < 0)))
    # Tabela VI
    pool = collections.defaultdict(list)
    for c in out:
        if c["cross"]:
            continue
        par = c["par_d"]
        if not c["falha"]:
            pool["Ciclos aprovados"].append(c["tt"] - M.previsto_aprovado(par))
        else:
            cod = D["falhas"].get(c["idf"], {}).get("codigo")
            if cod in M._COD_PASSO:
                for g, cs in GRUPOS_VI.items():
                    if cod in cs:
                        pool[g].append(c["tt"] - M.previsto_falha(par, M._COD_PASSO[cod]))
    w("Tabela VI (residuo = TEMPOTESTE - duracao prevista):")
    for g in list(GRUPOS_VI) + ["Ciclos aprovados"]:
        v = pool[g]
        w(f"  {g:18s} n={len(v):6d} mediana {statistics.median(v):6.1f}  p10 {M._pct(v, .10):6.1f}  p90 {M._pct(v, .90):6.1f}")
    a = pool["Falha em P20/P30"]
    w(f"  P20/P30 com residuo entre 0 e 3 s: {sum(0 <= r <= 3 for r in a)}/{len(a)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--novo", required=True, help="dump mais recente (ex.: dump_sintetico.sql)")
    ap.add_argument("--velho", default=None, help="dump anterior, para comparar (ex.: dump_sintetico.sql)")
    args = ap.parse_args()
    linhas = []

    def w(s=""):
        print(s)
        linhas.append(s)

    res = {}
    for nome, path in (("DUMP ANTERIOR", args.velho), ("DUMP NOVO", args.novo)):
        if not path:
            continue
        D = carregar(path)
        out, cal = avaliar_tudo(D)
        res[nome] = (D, out, cal)
        relatorio(f"{nome}: {path}", D, out, cal, w)
    if args.velho:
        ov = {c["id"]: c for c in res["DUMP ANTERIOR"][1]}
        on = {c["id"]: c for c in res["DUMP NOVO"][1]}
        comuns = set(ov) & set(on)
        novos = sorted(set(on) - set(ov))
        w("\n################ COMPARACAO ################")
        w(f"ciclos comuns {len(comuns)}; novos {len(novos)}; ausentes no novo {len(set(ov) - set(on))}")
        mud = [i for i in comuns if (ov[i]['idf'], ov[i]['valores'], ov[i]['tt'], ov[i]['par']) != (on[i]['idf'], on[i]['valores'], on[i]['tt'], on[i]['par'])]
        w(f"comuns com dado alterado: {len(mud)}; com veredito alterado: {sum(ov[i]['flags'] != on[i]['flags'] for i in comuns)}")
        nn = [on[i] for i in novos]
        if nn:
            tp, fn, fp, tn = conta(nn, lambda f: True, False)
            w(f"ciclos novos: {min(c['dt'] for c in nn)} a {max(c['dt'] for c in nn)}; TP {tp} FN {fn} FP {fp} TN {tn}; "
              f"paradas {sum(c['stop'] for c in nn)}; rotulagem {sum(c['cross'] for c in nn)}; FP so phi9 "
              f"{sum(1 for c in nn if (not c['falha']) and c['flags'] == {'phi5'})}")
            w("revisoes de receita usadas pelos ciclos novos e ausentes antes: " + str(sorted(set(c['par'] for c in nn) - set(c['par'] for c in ov.values()))))
    with open("analise_dumps_resultado.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    print("\n(salvo em analise_dumps_resultado.txt)")


if __name__ == "__main__":
    main()
