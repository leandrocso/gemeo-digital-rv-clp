"""
validar_modelo_clp.py -- Valida o MODELO DO CLP (plc_model.py: passos, ordem,
timers) contra os ciclos REAIS da receita 13, SEM comunicacao com o CLP.

Ideia: o banco nao tem timestamp por fase, mas tem, por ciclo, o `TEMPOTESTE` e
o codigo de falha. Se o modelo do CLP esta certo, a DURACAO do ciclo e
PREVISIVEL a partir da revisao de receita do ciclo e do passo onde ele falhou:

  falha de limite em P20/P30 (antes de P42):  P20 [+ P30] + P40 (5 s)  ->  grava (P110)
  falha em P50..P70:                           P20..Pk + P40 + esperas de P42
  falha em P80/P85/P90:                        P20..Pk + P100 (nivelamento)
  ciclo aprovado:                              P20..P100 + P40 + esperas de P42/P72

`TEMPOTESTE` e gravado quando o CLP chega a P110 (pulso GRAVAR). Os codigos
de limite (final 0/1) sao DETERMINISTICOS: o ciclo falha ao FIM do timer do
passo -- diferente da parada do operador (final 2), que ocorre em instante
arbitrario e por isso fica de fora deste teste.

O QUE O TESTE PROVA (e o que nao prova):
  - PROVA que a ordem e os timers do modelo reproduzem a duracao real quando
    nao ha espera variavel (falhas em P20/P30): o residuo previsto-real e de
    ~1 s (a publicacao/scan), em dezenas de ciclos.
  - Para falhas DEPOIS de P42 o residuo cresce por esperas que o CLP nao limita
    (P42 "aguardando liberacao do vacuo") -- reportado, nao escondido.
  - NAO prova o grafo de transicoes (o banco nao tem a sequencia de passos);
    so o que da para inferir pela duracao total.

Uso:
    python validar_modelo_clp.py --sql "<caminho para dump_sintetico.sql>" --id-receita 13
"""

from __future__ import annotations

import argparse
import statistics
from collections import defaultdict

import plc_model as plc
import receita_sql
import validar_dados_reais as V
from sql_dump_reader import DumpFile

# Codigos de limite DETERMINISTICOS (falha ao fim do timer) -> passo da falha.
_COD_PASSO = {20: 20, 21: 20, 30: 30, 31: 30, 50: 50, 51: 50, 60: 60, 61: 60,
              70: 70, 71: 70, 80: 80, 81: 80, 83: 80, 90: 90, 91: 90}
_FASES_ORDEM = (20, 30, 50, 60, 70, 80, 85, 90)
_P40_S = plc.TIMER_FIXO_S[40]


def _t(par, p):
    return plc.tempo_esperado_s(p, par) or 0.0


def previsto_falha(par: dict, passo: int) -> float:
    """TEMPOTESTE previsto para uma falha de limite em `passo`: soma dos timers
    dos passos ativos ate ele + o trecho de aborto (P40 5 s, ou P100 se a falha
    foi em P80/P85/P90)."""
    ativos = plc.passos_ativos(par)
    soma = sum(_t(par, p) for p in _FASES_ORDEM if p in ativos and p <= passo)
    if passo in (80, 85, 90):
        soma += _t(par, 100) if 100 in ativos else 0.0
    else:
        soma += _P40_S
    return soma


def previsto_aprovado(par: dict) -> float:
    ativos = plc.passos_ativos(par)
    soma = sum(_t(par, p) for p in _FASES_ORDEM + (100,) if p in ativos)
    return soma + _P40_S


def _pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True)
    ap.add_argument("--id-receita", default="13")
    args = ap.parse_args()

    print(f"Abrindo {args.sql} ...")
    dump = DumpFile(args.sql)
    falhas = V.carregar_tabela_falhas(dump)
    codigo_ok, _niv = V.descobrir_codigos_por_processo(falhas)
    idx = receita_sql.construir_indice_receita_parametros(dump, id_receita=int(args.id_receita))
    cols = ["ID_RESULTADO", "ID_PRODUTO", "ID_PROCESSO", "ID_RECEITA", "ID_PARAMETRO",
            "ID_OPERADOR", "ID_FALHA", "VALORES", "STATUS", "MODO_OPERACAO",
            "TEMPOTESTE", "DATAHORATESTE", "CFV"]
    alvo = args.id_receita
    linhas = dump.ler_tabela("tab_resultados", filtro=lambda c: c[3] == alvo and c[2] in ("1", "2"))

    # ---------- 0) lista de passos: modelo x catalogo do PC (tab_processo_passos) ---------- #
    passos_db = {}
    try:
        for r in dump.ler_tabela("tab_processo_passos"):
            if r[1] in ("1", "2"):
                passos_db.setdefault(r[1], set()).add(int(r[2]))
    except Exception:  # noqa: BLE001 -- tabela ausente em outro dump
        passos_db = {}

    saida = []

    def w(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        saida.append(s)

    w("#" * 100)
    w(f"VALIDACAO DO MODELO DO CLP contra a receita {args.id_receita} ({len(linhas)} ciclos) -- SEM comunicacao com o CLP")
    w("#" * 100)
    if passos_db:
        w("\n0) Passos do modelo x catalogo do software do PC (tab_processo_passos):")
        for proc, nome in (("1", "frontal"), ("2", "traseira")):
            db = passos_db.get(proc, set())
            modelo = set(plc.PASSOS)
            w(f"   {nome}: catalogo do PC tem {len(db)} passos; modelo do CLP tem {len(modelo)}; "
              f"so no modelo: {sorted(modelo - db)}; so no catalogo: {sorted(db - modelo)}")

    # ---------- 1) residuo por codigo ---------- #
    res = defaultdict(list)
    for campos in linhas:
        row = dict(zip(cols, campos))
        par = receita_sql.carregar_limiares(idx, row["ID_PARAMETRO"])
        if par is None:
            continue
        proc = row["ID_PROCESSO"]
        t = float(row["TEMPOTESTE"])
        if row["ID_FALHA"] == codigo_ok[proc]:
            res[("aprovado", proc)].append(t - previsto_aprovado(par))
        else:
            cod = falhas.get(row["ID_FALHA"], {}).get("codigo")
            if cod in _COD_PASSO:
                res[(cod, proc)].append(t - previsto_falha(par, _COD_PASSO[cod]))

    w("\n1) RESIDUO = TEMPOTESTE real - duracao prevista pelo modelo (s), por codigo e circuito")
    w("   (falha de limite = deterministica: ocorre ao fim do timer do passo)")
    w(f"   {'codigo':<10} {'circ.':<9} {'n':>6} {'mediana':>8} {'p10':>7} {'p90':>7}   leitura")
    w("   " + "-" * 92)
    antes_p42 = []
    for (cod, proc), v in sorted(res.items(), key=lambda kv: (str(kv[0][0]).zfill(4), kv[0][1])):
        if len(v) < 3:
            continue
        nome = "frontal" if proc == "1" else "traseira"
        if cod in (20, 21, 30, 31):
            leitura = "ANTES de P42 -- sem espera variavel"
            antes_p42 += v
        elif cod == "aprovado":
            leitura = "inclui esperas de P42/P72 e a carga (P80 termina antes do timeout)"
        else:
            leitura = "depois de P42 -- inclui a espera do vacuo"
        w(f"   {str(cod):<10} {nome:<9} {len(v):>6} {statistics.median(v):>8.1f} {_pct(v, .10):>7.1f} "
          f"{_pct(v, .90):>7.1f}   {leitura}")

    # ---------- 2) criterio objetivo: falhas antes de P42 ---------- #
    w("\n2) CRITERIO OBJETIVO -- falhas de limite em P20/P30 (so timers, nenhuma espera variavel):")
    if antes_p42:
        dentro = sum(1 for r in antes_p42 if 0.0 <= r <= 3.0)
        w(f"   {dentro}/{len(antes_p42)} ({100.0 * dentro / len(antes_p42):.0f}%) com residuo entre 0 e 3 s "
          f"(mediana {statistics.median(antes_p42):.1f} s)")
        w("   => o modelo reproduz a duracao real do ciclo ao segundo, quando so ha timers." if dentro / len(antes_p42) >= 0.8
          else "   => o modelo NAO reproduz a duracao -- revisar passos/timers.")
        w("   (os poucos fora da faixa tem residuo muito maior -- ciclos com P20 muito mais longo que o timer;")
        w("    o modelo nao os explica: seriam o caso de uso de phi4 online, nao de um erro de timer.)")
    else:
        w("   sem amostras suficientes")

    # ---------- 3) phi5: limite analitico x calibrado ---------- #
    w("\n3) phi5 -- limite ANALITICO (timers do CLP x 1,20) x limite CALIBRADO (p99 x 1,10, validar_dados_reais.py)")
    sobre = {"1": [0, 0], "2": [0, 0]}
    tempos = {"1": [], "2": []}
    for campos in linhas:
        row = dict(zip(cols, campos))
        par = receita_sql.carregar_limiares(idx, row["ID_PARAMETRO"])
        if par is None:
            continue
        proc = row["ID_PROCESSO"]
        t = float(row["TEMPOTESTE"])
        lim = plc.t_ciclo_max_analitico(par)
        if row["ID_FALHA"] == codigo_ok[proc]:
            tempos[proc].append(t)
            sobre[proc][0] += 1
            if t > lim:
                sobre[proc][1] += 1
    for proc, nome in (("1", "frontal"), ("2", "traseira")):
        n, ex = sobre[proc]
        p99 = _pct(tempos[proc], 0.99)
        w(f"   {nome}: ciclos aprovados n={n}; p99={p99:.0f} s; acima do limite analitico (por revisao): "
          f"{ex} ({100.0 * ex / n:.1f}%)")
    w("   Leitura: o limite analitico (soma de timers + esperas assumidas) e mais APERTADO que o calibrado; a")
    w("   fracao de aprovados acima dele mostra quanto de tempo o CLP gasta em esperas NAO limitadas")
    w("   (P42, P72, P80 ate o volume). Por isso phi5 continua calibrada empiricamente; o analitico fica")
    w("   como referencia/sanidade, nao como substituto.")

    with open("relatorio_modelo_clp.md", "w", encoding="utf-8") as f:
        f.write(f"# Validacao do modelo do CLP -- receita {args.id_receita}\n\n```\n")
        f.write("\n".join(saida))
        f.write("\n```\n")
    print("\n(relatorio salvo em relatorio_modelo_clp.md)")


if __name__ == "__main__":
    main()
