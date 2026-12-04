"""
gerar_amostra.py -- Exporta uma AMOSTRA dos ciclos reais da receita 13 (Recipe A)
para arquivos .h em C, com ENTRADA + SAIDA ESPERADA (calculada pela versao
Python ja validada), para o teste diferencial da Fase 2 (ver diferencial.c).

Cobre as quatro funcoes do nucleo que REALMENTE sao avaliadas contra dado real
em validar_dados_reais.py:
  - check_janela_na_fase  (phi1/phi3/janela_P20/janela_P90)
  - check_perda_maxima    (perda_P30/perda_P60 -- TARGET = perda maxima, codigo do CLP)
  - check_falha_nao_reportada (phi2)
  - check_phi5_duracao_ciclo (phi5, via um trace sintetico de 2 pontos que
    reproduz EXATAMENTE a comparacao TEMPOTESTE > T_ciclo_max usada em
    validar_dados_reais.py -- ver comentario abaixo)

check_transicoes_validas (phi6 ONLINE) tambem entra, mas com TRACES de passos
GERADOS (caminhadas validas e mutantes sobre o grafo do CLP de plc_model.py),
nao com ciclos do banco -- o banco nao tem a sequencia de passos. O oraculo e o
Python validado (monitor_core.check_transicoes_validas).

phi4 e a phi6 de sequencia fixa NAO entram aqui -- tab_resultados nao tem timestamp por fase,
entao nao ha "resultado esperado real" para diferenciar contra (ver README,
"Limitacao confirmada"). Elas sao verificadas so simbolicamente (ESBMC),
nao diferencialmente.

Uso:
    python gerar_amostra.py --sql "<caminho para dump_sintetico.sql>" [--n 600]
"""

from __future__ import annotations

import argparse
import random
import sys

sys.path.insert(0, "..")
from sql_dump_reader import DumpFile  # noqa: E402
import receita_sql  # noqa: E402
from validar_dados_reais import (  # noqa: E402
    parse_valores_pv, carregar_tabela_falhas, descobrir_codigos_por_processo,
    calcular_calibracao_phi5,
)
import monitor_core as core  # noqa: E402

TIMESTAMP_INEXISTENTE_PY = -1.0


def gerar(sql_path: str, n_por_categoria: int, seed: int = 42):
    random.seed(seed)
    dump = DumpFile(sql_path)
    falhas = carregar_tabela_falhas(dump)
    codigo_ok, codigo_niv = descobrir_codigos_por_processo(falhas)
    idx = receita_sql.construir_indice_receita_parametros(dump, id_receita=13)
    linhas = dump.ler_tabela("tab_resultados", filtro=lambda c: c[3] == "13" and c[2] in ("1", "2"))
    cols = ["ID_RESULTADO", "ID_PRODUTO", "ID_PROCESSO", "ID_RECEITA", "ID_PARAMETRO",
            "ID_OPERADOR", "ID_FALHA", "VALORES", "STATUS", "MODO_OPERACAO",
            "TEMPOTESTE", "DATAHORATESTE", "CFV"]
    calib = calcular_calibracao_phi5(linhas, cols, codigo_ok, idx)

    # -------------------------------------------------------------- #
    # 1) check_janela_na_fase -- (v, minimo, maximo) -> esperado       #
    # -------------------------------------------------------------- #
    janela_ok, janela_viol_min, janela_viol_max_exato, janela_viol_max_acima = [], [], [], []
    for campos in linhas:
        row = dict(zip(cols, campos))
        params = receita_sql.carregar_limiares(idx, row["ID_PARAMETRO"])
        if params is None:
            continue
        pv = parse_valores_pv(row["VALORES"])
        for fase in receita_sql.fases_com_janela(params):
            if fase not in pv:
                continue
            lim = params[fase]
            v, mn, mx = pv[fase], lim["min"], lim["max"]
            item = (v, mn, mx)
            if v < mn:
                janela_viol_min.append(item)
            elif v == mx:
                janela_viol_max_exato.append(item)
            elif v > mx:
                janela_viol_max_acima.append(item)
            else:
                janela_ok.append(item)

    def amostra(lst, k):
        return random.sample(lst, min(k, len(lst)))

    janela_amostra = (
        amostra(janela_ok, n_por_categoria)
        + amostra(janela_viol_min, n_por_categoria)
        + amostra(janela_viol_max_exato, n_por_categoria)  # o caso da correcao de fronteira
        + amostra(janela_viol_max_acima, n_por_categoria)
    )
    random.shuffle(janela_amostra)

    janela_casos = []
    for v, mn, mx in janela_amostra:
        n, states, valor = 1, [0], [v]
        res = core.check_janela_na_fase(n, states, valor, 0, mn, mx)
        janela_casos.append((v, mn, mx, res[0], res[1], res[2], res[3]))

    # -------------------------------------------------------------- #
    # 1b) check_perda_maxima -- (v, limite) -> esperado (P30/P60)      #
    # -------------------------------------------------------------- #
    perda_ok, perda_igual, perda_acima = [], [], []
    for campos in linhas:
        row = dict(zip(cols, campos))
        params = receita_sql.carregar_limiares(idx, row["ID_PARAMETRO"])
        if params is None:
            continue
        pv = parse_valores_pv(row["VALORES"])
        for fase in receita_sql.fases_com_perda_maxima(params):
            if fase not in pv:
                continue
            v, lim = pv[fase], params[fase]["target"]
            if v > lim:
                perda_acima.append((v, lim))
            elif v == lim:
                perda_igual.append((v, lim))
            else:
                perda_ok.append((v, lim))
    perda_amostra = (
        amostra(perda_ok, n_por_categoria)
        + amostra(perda_igual, n_por_categoria)   # a fronteira FECHADA (== limite nao viola)
        + amostra(perda_acima, n_por_categoria)
    )
    random.shuffle(perda_amostra)
    perda_casos = []
    for v, lim in perda_amostra:
        res = core.check_perda_maxima(1, [0], [v], 0, lim)
        perda_casos.append((v, lim, res[0], res[1], res[2], res[3]))

    # -------------------------------------------------------------- #
    # 2) check_falha_nao_reportada -- (id_falha, codigo_proibido)      #
    # -------------------------------------------------------------- #
    falha_amostra = []
    vistos = set()
    for campos in linhas:
        row = dict(zip(cols, campos))
        proc = row["ID_PROCESSO"]
        chave = (row["ID_FALHA"], proc)
        if chave in vistos:
            continue
        vistos.add(chave)
        falha_amostra.append((int(row["ID_FALHA"]), int(codigo_niv[proc])))
    random.shuffle(falha_amostra)
    falha_amostra = falha_amostra[: n_por_categoria * 2]

    falha_casos = []
    for id_falha, codigo_proibido in falha_amostra:
        res = core.check_falha_nao_reportada(id_falha, codigo_proibido)
        falha_casos.append((id_falha, codigo_proibido, res[0], res[1], res[2], res[3]))

    # -------------------------------------------------------------- #
    # 3) check_phi5_duracao_ciclo -- via trace sintetico de 2 pontos   #
    #    que reproduz a comparacao real (TEMPOTESTE x T_ciclo_max):    #
    #    states=[P20, PROCESS_END], t_in=[0, TEMPOTESTE], t_out=[-1,-1]#
    #    (t_out nao importa p/ o caso (a); dur = t_in[1]-t_in[0] =     #
    #    TEMPOTESTE, exatamente a mesma conta de avaliar_ciclo_real).  #
    # -------------------------------------------------------------- #
    from automaton import Phase

    phi5_amostra = []
    for campos in linhas:
        row = dict(zip(cols, campos))
        proc = row["ID_PROCESSO"]
        t_ciclo_max = calib.get(proc, (None, None))[0]
        if t_ciclo_max is None:
            continue
        phi5_amostra.append((float(row["TEMPOTESTE"]), t_ciclo_max))
    random.shuffle(phi5_amostra)
    # estratifica: alguns bem abaixo do limite, alguns bem acima
    abaixo = [x for x in phi5_amostra if x[0] <= x[1]]
    acima = [x for x in phi5_amostra if x[0] > x[1]]
    phi5_amostra = amostra(abaixo, n_por_categoria * 2) + amostra(acima, n_por_categoria * 2)
    random.shuffle(phi5_amostra)

    phi5_casos = []
    for tempoteste, t_ciclo_max in phi5_amostra:
        states = [int(Phase.P20), int(Phase.PROCESS_END)]
        t_in = [0.0, tempoteste]
        t_out = [TIMESTAMP_INEXISTENTE_PY, TIMESTAMP_INEXISTENTE_PY]
        res = core.check_phi5_duracao_ciclo(
            2, states, t_in, t_out, int(Phase.P20), int(Phase.PROCESS_END), t_ciclo_max
        )
        phi5_casos.append((tempoteste, t_ciclo_max, res[0], res[1], res[2], res[3]))

    return janela_casos, perda_casos, falha_casos, phi5_casos


def gerar_transicoes(n_casos: int = 300, seed: int = 11):
    """Casos para check_transicoes_validas: caminhadas validas e mutantes sobre as
    arestas observaveis de frontal e traseira. Devolve (arestas_por_circuito, casos)."""
    import plc_model as plc
    from online_monitor import parametros_da_config

    rng = random.Random(seed)
    arestas = []
    for circ in ("frontal", "traseira"):
        f, t = plc.arestas_para_nucleo(circ, parametros_da_config(circ))
        arestas.append((f, t))
    n_estados = plc.NUM_PASSOS
    casos = []
    while len(casos) < n_casos:
        ci = rng.randrange(2)
        f, t = arestas[ci]
        suc = {}
        for a, b in zip(f, t):
            suc.setdefault(a, []).append(b)
        # caminhada valida a partir do repouso (P10)
        s = [plc.IDX[10]]
        for _ in range(rng.randrange(0, 7)):
            nxt = suc.get(s[-1])
            if not nxt:
                break
            s.append(rng.choice(nxt))
        modo = rng.randrange(4)
        if modo == 1 and len(s) > 1:                      # mutante: troca um estado
            s[rng.randrange(len(s))] = rng.randrange(n_estados)
        elif modo == 2 and len(s) > 1:                    # mutante: troca o primeiro
            s[0] = rng.randrange(n_estados)
        elif modo == 3:                                   # mutante: sequencia aleatoria
            s = [rng.randrange(n_estados) for _ in range(rng.randrange(0, 8))]
        s = s[:8]
        inicial = plc.IDX[10] if rng.random() < 0.8 else -1
        res = core.check_transicoes_validas(len(s), s, f, t, len(f), inicial)
        casos.append((ci, len(s), s + [0] * (8 - len(s)), inicial, res[0], res[1], res[2], res[3]))
    return arestas, casos


def escreve_header_transicoes(path, arestas, casos):
    linhas = []
    linhas.append("/* Gerado por gerar_amostra.py -- NAO editar a mao.")
    linhas.append(f" * {len(casos)} traces de passos (validos e mutantes) sobre o grafo do CLP, oraculo = Python. */")
    linhas.append("")
    linhas.append(f"#define TRANS_N {len(casos)}")
    linhas.append("")
    for ci, nome in enumerate(("FRONTAL", "TRASEIRA")):
        ef, et = arestas[ci]
        linhas.append(f"#define EDGES_{nome}_N {len(ef)}")
        linhas.append(f"static const int edges_{nome.lower()}_from[{len(ef)}] = {{{', '.join(map(str, ef))}}};")
        linhas.append(f"static const int edges_{nome.lower()}_to[{len(et)}] = {{{', '.join(map(str, et))}}};")
        linhas.append("")
    linhas.append("typedef struct {")
    for decl in ("int circ;", "int n;", "int states[8];", "int inicial;", "int esp_violado;",
                 "int esp_indice;", "double esp_valor;", "double esp_limite;"):
        linhas.append("    " + decl)
    linhas.append("} trans_caso;")
    linhas.append("")
    linhas.append("static const trans_caso trans[TRANS_N] = {")
    for ci, n, st, ini, v, i, o, l in casos:
        linhas.append(f"    {{{ci}, {n}, {{{', '.join(map(str, st))}}}, {ini}, {v}, {i}, {o!r}, {l!r}}},")
    linhas.append("};")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")


def escreve_header(path, nome_array, campos, casos, tipos):
    """Escreve um vetor de structs C `{campos...}` -- um literal por caso."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"/* Gerado por gerar_amostra.py -- NAO editar a mao.\n")
        f.write(f" * {len(casos)} casos reais da receita 13 (Recipe A), banco dump_sintetico.sql. */\n\n")
        f.write(f"#define {nome_array.upper()}_N {len(casos)}\n\n")
        f.write(f"typedef struct {{\n")
        for campo, tipo in zip(campos, tipos):
            f.write(f"    {tipo} {campo};\n")
        f.write(f"}} {nome_array}_caso;\n\n")
        f.write(f"static const {nome_array}_caso {nome_array}[{nome_array.upper()}_N] = {{\n")
        for c in casos:
            valores = ", ".join(_fmt_c(x) for x in c)
            f.write(f"    {{{valores}}},\n")
        f.write("};\n")


def _fmt_c(x):
    if isinstance(x, float):
        return repr(x)
    return str(x)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sql", required=True)
    ap.add_argument("--n", type=int, default=150, help="casos por categoria (default 150)")
    args = ap.parse_args()

    janela_casos, perda_casos, falha_casos, phi5_casos = gerar(args.sql, args.n)

    escreve_header(
        "amostra_janela.h", "janela",
        ["v", "minimo", "maximo", "esp_violado", "esp_indice", "esp_valor", "esp_limite"],
        janela_casos,
        ["double", "double", "double", "int", "int", "double", "double"],
    )
    escreve_header(
        "amostra_perda.h", "perda",
        ["v", "limite_perda", "esp_violado", "esp_indice", "esp_valor", "esp_limite"],
        perda_casos,
        ["double", "double", "int", "int", "double", "double"],
    )
    escreve_header(
        "amostra_falha.h", "falha",
        ["id_falha", "codigo_proibido", "esp_violado", "esp_indice", "esp_valor", "esp_limite"],
        falha_casos,
        ["int", "int", "int", "int", "double", "double"],
    )
    escreve_header(
        "amostra_phi5.h", "phi5",
        ["tempoteste", "t_ciclo_max", "esp_violado", "esp_indice", "esp_valor", "esp_limite"],
        phi5_casos,
        ["double", "double", "int", "int", "double", "double"],
    )

    print(f"janela: {len(janela_casos)} casos -> amostra_janela.h")
    arestas, trans_casos = gerar_transicoes()
    escreve_header_transicoes("amostra_transicoes.h", arestas, trans_casos)
    invalidos = sum(1 for c in trans_casos if c[4] == 1)
    print(f"transicoes (phi6 online): {len(trans_casos)} traces ({invalidos} violados) -> amostra_transicoes.h")
    print(f"perda (P30/P60): {len(perda_casos)} casos -> amostra_perda.h")
    print(f"falha (phi2): {len(falha_casos)} casos -> amostra_falha.h")
    print(f"phi5: {len(phi5_casos)} casos -> amostra_phi5.h")
