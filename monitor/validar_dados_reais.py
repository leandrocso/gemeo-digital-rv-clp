"""
validar_dados_reais.py -- Valida o monitor (phi1..phi6 + janelas genericas)
contra os ciclos REAIS de uma receita (banco dump_sintetico.sql, tabela
tab_resultados), comparando com o que a maquina de fato registrou
(STATUS / ID_FALHA).

Uso:
    python validar_dados_reais.py --sql "<caminho para dump_sintetico.sql>" --id-receita 13

O que este script faz (nesta ordem):
  1. Confirma, a partir de tab_falhas_processo, o codigo de ID_FALHA que
     significa "falha de nivelamento" em cada circuito (frontal/traseira) e
     o codigo que significa "sem falha" em cada um -- NAO sao os mesmos
     numeros nos dois circuitos, e NAO dependem da receita (sao por
     PROCESSO em tab_falhas_processo).
  2. Constroi o indice de tab_receita_parametros (todas as revisoes da
     receita pedida) para poder buscar, POR CICLO, os limiares E as fases
     ATIVAS que valiam naquele momento (via receita_sql).
  3. Para cada ciclo com o ID_RECEITA pedido (frontal + traseira -- embreagem
     fica fora do escopo deste roteiro), avalia phi1/phi2/phi3/janelas
     genericas/perda_P30/perda_P60/phi5 com os dados reais e compara com
     STATUS/ID_FALHA. Ciclos que o OPERADOR interrompeu (codigos "PROCESSO
     INTERROMPIDO") e ciclos em ANOMALIA_ROTULAGEM ficam em categorias
     proprias, fora de TP/FN/FP/TN (ver "CATEGORIAS" abaixo).
  4. Imprime o relatorio final: taxa de verdadeiro positivo, taxa de falso
     positivo, e a lista de falsos negativos / falsos positivos com detalhe
     -- pronto para colar na Secao V do artigo.

--------------------------------------------------------------------------------
GENERALIZACAO: janelas por fase ATIVA, nao so P50/P80
--------------------------------------------------------------------------------
`receita_sql.fases_com_janela(parametros)` devolve, POR REVISAO, quais fases
estao ativas E tem MIN/MAX definidos -- pode incluir mais fases do que
P50/P80 dependendo da receita (a Recipe A tambem ativa janela para P20 e P90).
`avaliar_ciclo_real` itera sobre essa lista em vez de checar só duas fases
fixas; os resultados usam os nomes historicos phi1 (P80) e phi3 (P50) e um
nome generico `janela_<FASE>` para qualquer outra (ver monitor.py, mesma
convencao do monitor sintetico).

--------------------------------------------------------------------------------
PERDA MAXIMA em P30 e P60 (derivada do codigo do CLP)
--------------------------------------------------------------------------------
P30 (teste de pressao) e P60 (teste de vacuo) so tem TARGET na receita, mas o
programa do CLP (fabricante, projeto TIA "PROJ_CLP") usa o TARGET (`DESEJADO`) como
PERDA MAXIMA tolerada, e o PV gravado nesses passos e a perda. A regra
`perda_<FASE>` (`PV > TARGET` viola, fronteira fechada -- ver
monitor_core.check_perda_maxima) e avaliada aqui para toda fase de
`receita_sql.fases_com_perda_maxima(parametros)`.

--------------------------------------------------------------------------------
CATEGORIAS (TP/FN/FP/TN so contam VIOLACOES reais de processo)
--------------------------------------------------------------------------------
  - ANOMALIA_ROTULAGEM: ID_FALHA e o codigo "sem falha" de OUTRO processo.
  - INTERROMPIDO_OPERADOR: codigos cuja descricao em tab_falhas_processo e
    "... PROCESSO INTERROMPIDO" (22, 32, 42, 52, 62, 72, 82, 87, 92, 102,
    112). No CLP, o final "2" e gerado pela borda de subida de `BPC1`
    ("BOTAO PARADA CABECOTE 1") em cada passo: e o OPERADOR parando o ciclo,
    NAO uma falha de processo (limite violado, tempo excedido). Reportado a
    parte -- inclusive quantos o monitor sinaliza "por acidente" (valores
    zerados / phi5) e quantos phi2 (que e baseada no ROTULO do equipamento)
    sinaliza. Nao entram em TP/FN, senao o VP/FN misturaria "o monitor pegou
    uma violacao" com "o operador apertou parar".
  - TP/FN/FP/TN: o resto.

--------------------------------------------------------------------------------
LIMITACAO CONFIRMADA: phi4 e phi6 NAO SAO AVALIAVEIS CONTRA DADO REAL
--------------------------------------------------------------------------------
phi4 (duracao por fase) e phi6 (conformidade de sequencia) precisam do
timestamp de ENTRADA e SAIDA de cada fase individual. tab_resultados so
guarda UM timestamp por ciclo inteiro (DATAHORATESTE) e UMA duracao total
(TEMPOTESTE) -- nao ha registro por fase nesta tabela. Investigamos se
tab_falhas_registro preencheria essa lacuna, cruzando as 1.189 falhas reais
(frontal+traseira) da receita 13 com os eventos do log (mesmo ID_FALHA e
mesmo processo): o DATA_FALHA coincide com o instante de FIM do ciclo
(DATAHORATESTE + TEMPOTESTE) -- 897 casos (75%) a no maximo 2 s (353 deles
exatos; a diferenca de 1-2 s e arredondamento de TEMPOTESTE), mais 44 a no
maximo 10 s; 220 nao tem evento na janela do ciclo (o log nao tem a linha) e
28 nem tem linha. Nenhum caso traz um timestamp intermediario utilizavel como
"entrada de fase" (1 unico e ambiguo). A limitacao e do BANCO: nenhuma tabela
preserva duracao por fase.
phi4/phi6 ficam N/A para todo registro real; phi5 (duracao do ciclo) e
aproximada usando TEMPOTESTE como proxy do trecho automatizado, com
T_ciclo_max CALIBRADO EMPIRICAMENTE a partir da propria distribuicao real
desta receita (ver calcular_calibracao_phi5) -- nunca reaproveitando o
numero calibrado de uma receita anterior.

TENTATIVA REJEITADA de aproximar phi6 via VALORES (correcao pos-validacao):
dois falsos negativos (ID_RESULTADO 106869/110618, "FALHA NA EVACUACAO -
PROCESSO INTERROMPIDO") tem TEMPOTESTE bem mais curto que o normal e as
fases finais (P80, P90) zeradas -- sinal visual de ciclo cortado antes de
completar. Testamos uma heuristica: "se, na ordem canonica das fases ativas
com janela, existe uma fase com PV != 0 seguida por uma fase ativa com PV
== 0,00, e o ciclo durou mais que ~10s (afasta o caso ja conhecido de
'ciclo que nem comecou'), considerar sequencia incompleta". A hipotese do
prompt original ("fase ausente no campo VALORES") NAO SE APLICA: o campo
VALORES e um TEMPLATE FIXO -- todas as fases conhecidas sempre aparecem
como chave, com 0,00 como valor-padrao quando a fase nao roda; nao ha
"ausencia" para detectar.

A heuristica adaptada ACERTA os dois casos-alvo (106869 e 110618, ambos
sinalizados corretamente), mas ao rodar contra TODOS os 18.996 ciclos
descobrimos 142-145 ciclos SEM FALHA REAL que tambem seriam sinalizados --
uma regressao inaceitavel (mais que triplicaria os falsos positivos atuais,
de 90 para >230). Causa raiz: nesta receita, o MIN de P80 e 0,00 -- ou seja,
"P80 = 0,00" e um valor DENTRO DA JANELA, plenamente legitimo em muitos
ciclos saudaveis, nao um sinal confiavel de "fase nao executada". A mesma
ambiguidade "0,00 = nao mediu ou 0,00 = mediu e deu zero" que ja explica a
maioria dos falsos positivos de janela (ver secao de FP no relatorio) torna
qualquer heuristica de "sequencia incompleta" baseada so em VALORES
nao-confiavel para esta receita. CONCLUSAO: phi6 continua N/A contra dado
real -- nao inventamos uma aproximacao que sabemos, por teste em escala,
que teria mais falso positivo que beneficio. A correcao de fato para estes
2 casos so viria de um timestamp de entrada/saida por fase, que este banco
nao tem (mesma limitacao de phi4 acima).

--------------------------------------------------------------------------------
ESCOPO DAS FALHAS REAIS vs. ESCOPO DAS PROPRIEDADES
--------------------------------------------------------------------------------
Nem toda falha que o equipamento sabe detectar tem uma propriedade formal
correspondente hoje. Os CODIGOS de tab_falhas_processo seguem uma convencao
estavel entre processos (dezena do codigo ~ numero da fase: 20=P20,
50=P50, 80=P80, 90=P90, 102=nivelamento) -- `_CODIGO_FAMILIA_POR_FASE`
mapeia isso uma vez, de forma receita-agnostica, e `_CODIGOS_EM_ESCOPO` e
sempre a uniao das familias das fases que o monitor CHECA (dinamico: muda
sozinho se uma receita futura ativar janela pra mais fases). Contar uma
falha fora dessas familias como "falso negativo do monitor" seria enganoso
-- e uma lacuna de ESCOPO (propriedade que ainda nao existe), nao um bug de
deteccao. O relatorio separa:
  - falhas DENTRO do escopo das checagens atuais;
  - falhas FORA do escopo -- reportadas a parte, para nao inflar a taxa de
    falso negativo com algo que nenhuma phi foi desenhada para pegar.
"""

from __future__ import annotations

import argparse
import sys
import re
from collections import Counter

import monitor_core as core
import receita_sql
from propriedades import legenda_nomes, rotulo   # catalogo (Fase 1): imprime nome do codigo + nome do artigo
from veredito import grava_b4_lote, linhas_b4, resumo_b4_lote   # veredito de 4 valores (Fase 2)
from sql_dump_reader import DumpFile

# Nucleo usado no lote: monitor_core.py (padrao) ou o codigo C verificado, via ctypes (--nucleo c; ver nucleo_c.py).
NUCLEO = core

_PV_RE = re.compile(r"([A-Z]+\d+)_PV_\d=R:([^}]*)")

# Familia de codigos (CODIGO em tab_falhas_processo) por fase -- convencao
# estavel entre processos e receitas (dezena do codigo ~ fase). Usada para
# saber se uma falha real esta "dentro do escopo" de alguma checagem de
# janela que o monitor faz PARA ESTA REVISAO (ver main()).
_CODIGO_FAMILIA_POR_FASE = {
    "P20": {20, 21, 22},
    "P30": {30, 31, 32},
    "P50": {50, 51, 52},
    "P60": {60, 61, 62},
    "P70": {70, 71, 72},
    "P80": {80, 81, 82, 83},
    "P85": {85, 86, 87},
    "P90": {90, 91, 92},
}
_CODIGO_NIVELAMENTO = {102}

def eh_interrupcao(info_falha: dict) -> bool:
    """True se o codigo de falha e "... PROCESSO INTERROMPIDO" (descricao em
    tab_falhas_processo) -- no CLP, o OPERADOR apertou `BPC1` (botao de parada
    do cabecote). Derivado da DESCRICAO, nao de uma lista fixa de codigos."""
    return "INTERROMPIDO" in info_falha.get("descricao", "").upper()


_NOME_PROCESSO = {"1": "frontal", "2": "traseira", "3": "embreagem"}

MARGEM_CALIBRACAO_PHI5 = 1.10  # decisao de engenharia: p99 + 10% (ver README)


def parse_valores_pv(valores: str) -> dict:
    """`{P20_PV_1=R:2,13}{P50_PV_1=R:1,32}...` -> {"P20": 2.13, "P50": 1.32, ...}."""
    out = {}
    for fase, valor_bruto in _PV_RE.findall(valores):
        out[fase] = float(valor_bruto.replace(",", "."))
    return out


def carregar_tabela_falhas(dump: DumpFile) -> dict:
    """tab_falhas_processo -> {id_falha (str): {"descricao":, "processo":, "codigo":int}}."""
    linhas = dump.ler_tabela("tab_falhas_processo")
    out = {}
    for id_falha, descricao, _troubleshoot, processo, codigo in linhas:
        out[id_falha] = {"descricao": descricao, "processo": processo, "codigo": int(codigo)}
    return out


def descobrir_codigos_por_processo(falhas: dict) -> tuple[dict, dict]:
    """Deriva, a partir de tab_falhas_processo (nao hardcoded, e NAO depende
    da receita -- e por PROCESSO):
      - codigo_ok[processo]      = ID_FALHA que significa "sem falha"
      - codigo_nivelamento[processo] = ID_FALHA que significa "falha de
        nivelamento - processo interrompido" (CODIGO=102)
    """
    codigo_ok = {}
    codigo_nivelamento = {}
    for id_falha, info in falhas.items():
        if info["descricao"] == "SEM FALHAS":
            codigo_ok[info["processo"]] = id_falha
        if info["codigo"] in _CODIGO_NIVELAMENTO:
            codigo_nivelamento[info["processo"]] = id_falha
    return codigo_ok, codigo_nivelamento


def avaliar_ciclo_real(valores: str, id_falha_real: str, tempoteste_s: float,
                        parametros: dict, codigo_falha_nivelamento: int,
                        t_ciclo_max: float | None):
    """Roda as checagens de janela (uma por fase ativa com MIN/MAX -- ver
    receita_sql.fases_com_janela), phi2 (redesenhada) e phi5 (aproximada,
    com T_ciclo_max ja calibrado e passado pronto) sobre UM ciclo real,
    reusando diretamente as funcoes de monitor_core.py (o mesmo nucleo do
    monitor sintetico) -- nao o pipeline Trace/run_monitor inteiro, porque
    phi4/phi6 exigiriam timestamp por fase que este dado nao tem (ver
    docstring do modulo).

    Retorna dict prop_id -> (violado: bool|None, detalhe: str). violado=None
    quer dizer "nao avaliavel" (dado ausente pra aquela propriedade).
    """
    pv = parse_valores_pv(valores)
    out = {}

    # IMPORTANTE: chama core.check_janela_na_fase (o MESMO nucleo do monitor
    # sintetico) em vez de reimplementar a comparacao aqui -- uma versao
    # anterior deste arquivo tinha sua PROPRIA logica inline (`v < min or
    # v > max`), que ficou desatualizada quando a fronteira de MAX foi
    # corrigida em monitor_core.py (ver check_janela_na_fase) e a correcao
    # silenciosamente NAO SE APLICOU aqui. Chamar a funcao do nucleo elimina
    # essa classe de bug -- so existe UMA definicao de "dentro da janela".
    for fase in receita_sql.fases_com_janela(parametros):
        lim = parametros[fase]
        prop_id = {"P80": "phi1", "P50": "phi3"}.get(fase, f"janela_{fase}")
        if fase in pv:
            v = pv[fase]
            v_cod, _idx, obs, limite_cruzado = NUCLEO.check_janela_na_fase(
                1, [0], [v], 0, lim["min"], lim["max"]
            )
            out[prop_id] = (
                v_cod == 1,
                f"{fase}={v:.2f} janela=[{lim['min']:.2f},{lim['max']:.2f}) limite_cruzado={limite_cruzado:.2f}",
            )
        else:
            out[prop_id] = (None, "dado ausente (PV nao encontrado no VALORES)")

    # perda_<FASE> -- P30 (teste de pressao) e P60 (teste de vacuo): o TARGET da
    # receita e a PERDA MAXIMA tolerada (codigo do CLP) e o PV gravado e a perda.
    # Mesma regra: so UMA definicao, em monitor_core.check_perda_maxima.
    for fase in receita_sql.fases_com_perda_maxima(parametros):
        prop_id = f"perda_{fase}"
        limite_perda = parametros[fase]["target"]
        if fase in pv:
            v = pv[fase]
            v_cod, _idx, obs, lim = NUCLEO.check_perda_maxima(1, [0], [v], 0, limite_perda)
            out[prop_id] = (v_cod == 1, f"{fase}: perda={v:.2f} limite(TARGET)={limite_perda:.2f}")
        else:
            out[prop_id] = (None, "dado ausente (PV nao encontrado no VALORES)")

    # phi2 -- REDESENHADA: G(ciclo -> ID_FALHA != codigo_falha_nivelamento).
    # (O codigo "de nivelamento" 102 e, no CLP, "PROCESSO INTERROMPIDO" no passo
    # 100 -- operador apertou BPC1 --; phi2 e uma checagem sobre o ROTULO do
    # equipamento, nao sobre um valor medido.)
    v_cod, _idx, obs, lim = NUCLEO.check_falha_nao_reportada(
        int(id_falha_real), int(codigo_falha_nivelamento)
    )
    out["phi2"] = (v_cod == 1, f"ID_FALHA={int(obs)} (proibido={int(lim)})")

    # phi5 -- aproximada via TEMPOTESTE, com T_ciclo_max CALIBRADO
    # EMPIRICAMENTE por circuito (calculado uma vez em main(), a partir da
    # distribuicao real DESTA receita -- ver calcular_calibracao_phi5).
    if t_ciclo_max is not None:
        if NUCLEO is core:
            violado = core.nao_finito(tempoteste_s) or tempoteste_s > t_ciclo_max
        else:   # --nucleo c: phi9 pelo proprio check_phi5_duracao_ciclo do codigo C (traco de 2 registros), nao pela comparacao direta
            violado = NUCLEO.duracao_ciclo_excede(tempoteste_s, t_ciclo_max)
        out["phi5"] = (violado, f"TEMPOTESTE={tempoteste_s:.0f}s limite={t_ciclo_max:.1f}s (calibrado empiricamente)")
    else:
        out["phi5"] = (None, "sem T_ciclo_max calibrado para este processo")

    # phi4 / phi6 -- N/A: tab_resultados nao tem timestamp por fase.
    out["phi4"] = (None, "N/A -- tab_resultados nao registra timestamp por fase")
    out["phi6"] = (None, "N/A -- tab_resultados nao registra timestamp por fase")

    return out


def calcular_calibracao_phi5(linhas, cols, codigo_ok, indice_receitas) -> dict:
    """Primeira passada sobre os ciclos: para cada processo, junta o
    TEMPOTESTE dos ciclos que o EQUIPAMENTO considerou sem falha e calcula
    T_ciclo_max = p99 x 1,10 -- SEMPRE derivado da distribuicao real desta
    receita especifica, nunca reaproveitado de uma receita anterior.

    Retorna {processo: (t_ciclo_max, stats)}, stats = (n, min, p50, p90, p95, p99, max).
    """
    amostras = {}
    for campos in linhas:
        row = dict(zip(cols, campos))
        processo = row["ID_PROCESSO"]
        if row["ID_FALHA"] != codigo_ok.get(processo):
            continue
        amostras.setdefault(processo, []).append(float(row["TEMPOTESTE"]))

    out = {}
    for processo, vals in amostras.items():
        vals = sorted(vals)
        n = len(vals)

        def pct(p, vals=vals, n=n):
            return vals[int(round(p * (n - 1)))]

        p99 = pct(0.99)
        t_ciclo_max = p99 * MARGEM_CALIBRACAO_PHI5
        stats = (n, vals[0], pct(0.5), pct(0.9), pct(0.95), p99, vals[-1])
        out[processo] = (t_ciclo_max, stats)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", required=True, help="Caminho para o dump dump_sintetico.sql")
    ap.add_argument("--id-receita", default="13", help="ID_RECEITA a validar (default: 13, 'Recipe A')")
    ap.add_argument("--limite-listagem", type=int, default=50,
                     help="Quantos casos de FN/FP detalhar no relatorio (default: 50)")
    ap.add_argument("--com-baselines", action="store_true",
                    help="Compara o monitor com o baseline de limiares e com o SPC (media +- 3 sigma); grava resultados/baselines/")
    ap.add_argument("--data-corte", default=None, metavar="AAAA-MM-DD",
                    help="Divisao cronologica: calibra tudo (phi9 etc.) so com ciclos ANTERIORES a esta data e reporta o teste (>= data); grava resultados/divisao_cronologica/")
    ap.add_argument("--fracao-projeto", type=float, default=None, metavar="F",
                    help="Como --data-corte, mas a data e a do ciclo na fracao F (0-1) de todos os ciclos ordenados (0,5 = mediana)")
    ap.add_argument("--auditoria", action="store_true",
                    help="Exporta resultados/auditoria/ (discordancias.csv, ABORTADO_REGISTRADO_APROVADO, metricas com/sem paradas)")
    ap.add_argument("--invalidos", action="store_true",
                    help="Lista os ciclos DADO_INVALIDO (TEMPOTESTE < 0 ou fora das faixas das provas) em resultados/dados_invalidos/")
    ap.add_argument("--saida", default="resultados", help="Pasta de saida dos relatorios novos (default: resultados)")
    ap.add_argument("--nucleo", choices=("py", "c"), default="py",
                    help="py (padrao): monitor_core.py; c: o codigo C verificado pelo ESBMC, via ctypes (precisa de c/libmonitor_core.*; ver construir_nucleo_c.py)")
    args = ap.parse_args()
    if args.nucleo == "c":
        global NUCLEO
        import nucleo_c
        try:
            nucleo_c.carrega()
        except FileNotFoundError as e:
            sys.exit(f"ERRO: {e}")
        NUCLEO = nucleo_c
        print("[nucleo] lote usando o nucleo em C (ctypes); phi9 por check_phi5_duracao_ciclo")

    # DumpFile: le o arquivo (dezenas de MB) UMA VEZ e reusa para as 3
    # tabelas -- ver sql_dump_reader.py. Antes cada ler_tabela(caminho, ...)
    # reabria e relia o dump inteiro do zero.
    print(f"Abrindo {args.sql} ...")
    dump = DumpFile(args.sql)

    print("Lendo tab_falhas_processo ...")
    falhas = carregar_tabela_falhas(dump)
    codigo_ok, codigo_nivelamento = descobrir_codigos_por_processo(falhas)
    print("Codigos 'sem falha' por processo (derivados de tab_falhas_processo):", codigo_ok)
    print("Codigos 'falha de nivelamento' por processo (CODIGO=102):", codigo_nivelamento)
    for proc in ("1", "2"):
        esperado = {"1": "30", "2": "70"}[proc]
        achado = codigo_nivelamento.get(proc)
        status = "OK" if achado == esperado else "DIVERGIU!"
        print(f"  processo {proc} ({_NOME_PROCESSO[proc]}): "
              f"esperado={esperado} achado={achado}  [{status}]")

    print(f"\nConstruindo indice de tab_receita_parametros (receita {args.id_receita}) ...")
    indice_receitas = receita_sql.construir_indice_receita_parametros(
        dump, id_receita=int(args.id_receita)
    )
    print(f"  {len(indice_receitas)} revisoes encontradas.")

    print(f"\nLendo tab_resultados (so ID_RECEITA={args.id_receita}, processos 1 e 2) ...")
    alvo_receita = args.id_receita
    linhas = dump.ler_tabela(
        "tab_resultados",
        filtro=lambda c: c[3] == alvo_receita and c[2] in ("1", "2"),
    )
    print(f"  {len(linhas)} ciclos encontrados.")

    cols = ["ID_RESULTADO", "ID_PRODUTO", "ID_PROCESSO", "ID_RECEITA", "ID_PARAMETRO",
            "ID_OPERADOR", "ID_FALHA", "VALORES", "STATUS", "MODO_OPERACAO",
            "TEMPOTESTE", "DATAHORATESTE", "CFV"]

    # ------------------------------------------------------------------ #
    # Calibracao de phi5 -- SEMPRE do zero, a partir desta receita.        #
    # ------------------------------------------------------------------ #
    print("\nCalculando calibracao empirica de T_ciclo_max (phi5) para esta receita ...")
    calibracao = calcular_calibracao_phi5(linhas, cols, codigo_ok, indice_receitas)
    for proc, (t_ciclo_max, stats) in sorted(calibracao.items()):
        n, mn, p50, p90, p95, p99, mx = stats
        print(f"  {_NOME_PROCESSO[proc]}: n={n} min={mn:.0f}s p50={p50:.0f}s p90={p90:.0f}s "
              f"p95={p95:.0f}s p99={p99:.0f}s max={mx:.0f}s  -> T_ciclo_max calibrado={t_ciclo_max:.1f}s")

    sem_revisao = []
    anomalia_rotulagem = []
    interrompidos = []
    tp, fp, fn, tn = [], [], [], []

    # Uniao das familias de codigo cobertas por ALGUMA fase que o monitor
    # checa em PELO MENOS UMA revisao encontrada (aproximacao pratica: usamos
    # a uniao de todas as revisoes da receita, ja que o conjunto de fases
    # com janela raramente muda entre revisoes da mesma receita).
    fases_checadas_em_algum_momento = set()
    for entrada in indice_receitas.values():
        fases_checadas_em_algum_momento.update(receita_sql.fases_com_janela(entrada["parametros"]))
        fases_checadas_em_algum_momento.update(receita_sql.fases_com_perda_maxima(entrada["parametros"]))
    codigos_em_escopo = set(_CODIGO_NIVELAMENTO)
    for fase in fases_checadas_em_algum_momento:
        codigos_em_escopo |= _CODIGO_FAMILIA_POR_FASE.get(fase, set())
    print(f"\nFases com checagem de janela/perda nesta receita: {sorted(fases_checadas_em_algum_momento)}")
    print(f"Codigos de falha 'dentro do escopo' (uniao): {sorted(codigos_em_escopo)}")

    for campos in linhas:
        row = dict(zip(cols, campos))
        processo = row["ID_PROCESSO"]
        parametros = receita_sql.carregar_limiares(indice_receitas, row["ID_PARAMETRO"])
        if parametros is None:
            sem_revisao.append(row)
            continue

        codigo_niv = codigo_nivelamento[processo]
        t_ciclo_max = calibracao.get(processo, (None, None))[0]
        resultados = avaliar_ciclo_real(
            row["VALORES"], row["ID_FALHA"], float(row["TEMPOTESTE"]),
            parametros, codigo_niv, t_ciclo_max,
        )

        monitor_detectou = any(v is True for v, _ in resultados.values())
        monitor_detectou_sem_phi5 = any(
            v is True for prop, (v, _) in resultados.items() if prop != "phi5"
        )
        real_falhou = row["ID_FALHA"] != codigo_ok[processo]

        cod_falha = falhas.get(row["ID_FALHA"], {}).get("codigo")
        dentro_do_escopo = cod_falha in codigos_em_escopo if real_falhou else None

        # Anomalia de rotulagem: o ID_FALHA gravado bate com o codigo "sem
        # falha" de OUTRO processo (ex. traseira com ID_FALHA=0, que e o
        # codigo de "sem falha" do frontal, nao da traseira). Isso NAO e uma
        # falha real catalogada -- e uma inconsistencia de registro do
        # proprio equipamento/software de controle. Ver relatorio.
        anomalia_cross_processo = real_falhou and any(
            row["ID_FALHA"] == c for p_outro, c in codigo_ok.items() if p_outro != processo
        )

        caso = {
            "row": row,
            "resultados": resultados,
            "real_falhou": real_falhou,
            "monitor_detectou_sem_phi5": monitor_detectou_sem_phi5,
            "dentro_do_escopo": dentro_do_escopo,
            "cod_falha": cod_falha,
            "desc_falha": falhas.get(row["ID_FALHA"], {}).get("descricao", "?"),
            "anomalia_cross_processo": anomalia_cross_processo,
            "interrompido_operador": real_falhou and eh_interrupcao(falhas.get(row["ID_FALHA"], {})),
        }

        # Categoria PROPRIA: ANOMALIA_ROTULAGEM. Estes ciclos NAO entram em
        # TP/FN/FP/TN -- ver docstring do modulo (secao de escopo) e o
        # motivo: o
        # ID_FALHA gravado nao corresponde a NENHUMA falha catalogada em
        # tab_falhas_processo para este processo -- e uma inconsistencia do
        # proprio sistema de controle, nao uma falha real nem uma ausencia
        # de deteccao do monitor.
        if caso["anomalia_cross_processo"]:
            anomalia_rotulagem.append(caso)
            continue

        # Categoria PROPRIA: INTERROMPIDO_OPERADOR (ver docstring do modulo).
        if caso["interrompido_operador"]:
            interrompidos.append(caso)
            continue

        if real_falhou and monitor_detectou:
            tp.append(caso)
        elif real_falhou and not monitor_detectou:
            fn.append(caso)
        elif (not real_falhou) and monitor_detectou:
            fp.append(caso)
        else:
            tn.append(caso)

    total_avaliado = len(tp) + len(fp) + len(fn) + len(tn)
    print(f"\n{len(sem_revisao)} ciclos IGNORADOS por falta de revisao de receita "
          f"correspondente em tab_receita_parametros (ID_PARAMETRO nao encontrado).")
    print(f"{len(anomalia_rotulagem)} ciclos em ANOMALIA_ROTULAGEM (separados, nao entram em TP/FN/FP/TN).")
    print(f"{len(interrompidos)} ciclos em INTERROMPIDO_OPERADOR (separados, nao entram em TP/FN/FP/TN).")
    print(f"{total_avaliado} ciclos avaliados em TP/FN/FP/TN (de {len(linhas)} lidos).")

    # ------------------------------------------------------------------ #
    # Relatorio                                                          #
    # ------------------------------------------------------------------ #
    linhas_relatorio = []

    def w(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        linhas_relatorio.append(s)

    w("\n" + "#" * 96)
    w("RELATORIO -- VALIDACAO CONTRA DADOS REAIS (receita", args.id_receita, ")")
    w("#" * 96)
    w(f"Concordancias positivas (TP: controlador reprovou, monitor alarmou): {len(tp)}")
    w(f"Discordancias          (FN: controlador reprovou, monitor aprovou): {len(fn)}")
    w(f"Discordancias          (FP: monitor alarmou, controlador aprovou): {len(fp)}")
    w(f"Concordancias negativas (TN: os dois aprovaram): {len(tn)}")
    w(f"Total de concordancias (TP+TN): {len(tp) + len(tn)}; discordancias (FN+FP): {len(fn) + len(fp)}")
    w(f"ANOMALIA_ROTULAGEM (categoria propria, fora de TP/FN/FP/TN): {len(anomalia_rotulagem)}")
    w(f"INTERROMPIDO_OPERADOR (categoria propria, fora de TP/FN/FP/TN): {len(interrompidos)}")
    w("Nomes das condicoes (nome no codigo = nome no artigo; so as avaliaveis neste lote):")
    for _linha in legenda_nomes("lote"):
        w(_linha)

    fn_dentro =[c for c in fn if c["dentro_do_escopo"]]
    fn_fora = [c for c in fn if not c["dentro_do_escopo"]]

    real_falhas_totais = len(tp) + len(fn)
    real_falhas_no_escopo = len(tp) + len(fn_dentro)

    taxa_vp_geral = 100.0 * len(tp) / real_falhas_totais if real_falhas_totais else float("nan")
    taxa_vp_escopo = 100.0 * len(tp) / real_falhas_no_escopo if real_falhas_no_escopo else float("nan")
    taxa_fp = 100.0 * len(fp) / (len(fp) + len(tn)) if (len(fp) + len(tn)) else float("nan")

    w()
    w(f"Taxa de verdadeiro positivo (GERAL, sobre todas as VIOLACOES reais, sem interrupcoes do operador): {taxa_vp_geral:.1f}%  "
      f"({len(tp)}/{real_falhas_totais})")
    w(f"Taxa de verdadeiro positivo (SO falhas DENTRO do escopo das checagens atuais): "
      f"{taxa_vp_escopo:.1f}%  ({len(tp)}/{real_falhas_no_escopo})")
    w(f"Taxa de falso positivo (sobre todos os ciclos sem falha real): {taxa_fp:.1f}%  "
      f"({len(fp)}/{len(fp) + len(tn)})")
    w(f"Falhas reais FORA do escopo das checagens atuais (nao contam na taxa de VP acima): "
      f"{len(fn_fora)}")

    # ------------------------------------------------------------------ #
    # Sensibilidade a phi5
    # ------------------------------------------------------------------ #
    todos_os_casos = tp + fp + fn + tn
    tp2 = sum(1 for c in todos_os_casos if c["real_falhou"] and c["monitor_detectou_sem_phi5"])
    fn2 = sum(1 for c in todos_os_casos if c["real_falhou"] and not c["monitor_detectou_sem_phi5"])
    fp2 = sum(1 for c in todos_os_casos if not c["real_falhou"] and c["monitor_detectou_sem_phi5"])
    tn2 = sum(1 for c in todos_os_casos if not c["real_falhou"] and not c["monitor_detectou_sem_phi5"])
    taxa_fp_sem_phi5 = 100.0 * fp2 / (fp2 + tn2) if (fp2 + tn2) else float("nan")
    w("\n" + "-" * 96)
    w("SENSIBILIDADE A phi5 (T_ciclo_max calibrado empiricamente PARA ESTA RECEITA, ver acima).")
    w("Comparando COM e SEM phi5, so para confirmar que a calibracao esta efetiva:")
    w("-" * 96)
    w(f"  COM phi5 (calibrada):  TP={len(tp)}  FP={len(fp)}  FN={len(fn)}  TN={len(tn)}   "
      f"taxa FP={taxa_fp:.1f}%")
    w(f"  SEM phi5:              TP={tp2}  FP={fp2}  FN={fn2}  TN={tn2}   taxa FP={taxa_fp_sem_phi5:.1f}%")
    diferenca_fp = len(fp) - fp2
    if diferenca_fp <= 0:
        w("  -> phi5 recalibrada nao esta gerando falsos positivos a mais que as demais checagens "
          "sozinhas -- calibracao efetiva.")
    else:
        w(f"  -> phi5 ainda responde por {diferenca_fp} falso(s) positivo(s) a mais mesmo apos a "
          f"calibracao -- considerar margem maior que +10% sobre o p99.")

    w("\n" + "-" * 96)
    w(f"INTERROMPIDO_OPERADOR ({len(interrompidos)} ciclos) -- categoria PROPRIA, NAO conta em TP/FN/FP/TN.")
    w("Codigos 'PROCESSO INTERROMPIDO': no CLP o OPERADOR apertou BPC1 (botao parada do cabecote) --")
    w("nao e violacao de limite nem de tempo. Reportados a parte para nao misturar 'o monitor pegou")
    w("uma violacao' com 'o operador parou o ciclo'.")
    w("-" * 96)
    contagem_int = Counter((c["cod_falha"], c["desc_falha"]) for c in interrompidos)
    for (cod, desc), qtd in sorted(contagem_int.items(), key=lambda kv: (-kv[1], kv[0][0] or 0)):
        w(f"  {qtd:>4}x  codigo {cod}: {desc}")
    int_qualquer = sum(1 for c in interrompidos if any(v is True for v, _ in c["resultados"].values()))
    int_sem_phi2 = sum(
        1 for c in interrompidos
        if any(v is True for p, (v, _) in c["resultados"].items() if p != "phi2")
    )
    int_phi2 = sum(1 for c in interrompidos if c["resultados"].get("phi2", (None, ""))[0] is True)
    w(f"  O monitor sinalizou ALGUMA propriedade em {int_qualquer}/{len(interrompidos)} "
      f"(incidental: PVs zerados apos o corte, phi5); sem contar phi2: {int_sem_phi2}/{len(interrompidos)}.")
    w(f"  phi2 (baseada no ROTULO do equipamento -- codigo 102) sinalizou {int_phi2}/{len(interrompidos)}.")
    w("  Nao ha deteccao propria de 'corte pelo operador' sem timestamp por fase (phi6 online).")

    w("\n" + "-" * 96)
    w(f"ANOMALIA_ROTULAGEM ({len(anomalia_rotulagem)} ciclos) -- categoria PROPRIA, NAO conta em")
    w("TP/FN/FP/TN. O ID_FALHA gravado bate com o codigo 'sem falha' de OUTRO processo. Isto NAO")
    w("e uma falha real catalogada em tab_falhas_processo para este processo -- e uma")
    w("inconsistencia de registro do proprio sistema de controle da maquina.")
    w("-" * 96)
    for c in anomalia_rotulagem[: args.limite_listagem]:
        r = c["row"]
        w(f"  ID_RESULTADO={r['ID_RESULTADO']} proc={_NOME_PROCESSO[r['ID_PROCESSO']]} "
          f"DATAHORA={r['DATAHORATESTE']} ID_FALHA={r['ID_FALHA']} "
          f"(codigo_ok esperado={codigo_ok[r['ID_PROCESSO']]})")
    if anomalia_rotulagem:
        datas = sorted({c["row"]["DATAHORATESTE"][:10] for c in anomalia_rotulagem})
        w(f"  datas envolvidas: {datas}")

    w("\n" + "-" * 96)
    w(f"FALSOS NEGATIVOS DENTRO DO ESCOPO ({len(fn_dentro)}) -- estes SIM sao gap do monitor:")
    w("-" * 96)
    w("phi4 (duracao por fase) nao e avaliavel contra dado real (ver docstring do modulo) -- se")
    w("a causa raiz de algum destes for 'TEMPO EXCEDIDO' de uma fase especifica, so phi4 cobriria,")
    w("e ela e confirmada inaplicavel aqui.")
    w("-" * 96)
    contagem_fn_dentro = Counter(c["desc_falha"] for c in fn_dentro)
    for desc, qtd in contagem_fn_dentro.most_common():
        w(f"  {qtd:>3}x  {desc}")
    for c in fn_dentro[: args.limite_listagem]:
        r = c["row"]
        w(f"  ID_RESULTADO={r['ID_RESULTADO']} proc={_NOME_PROCESSO[r['ID_PROCESSO']]} "
          f"DATAHORA={r['DATAHORATESTE']} ID_FALHA={r['ID_FALHA']} ({c['desc_falha']}) "
          f"codigo={c['cod_falha']}")
        for prop, (violado, detalhe) in c["resultados"].items():
            if violado is not None:
                w(f"      {rotulo(prop, 'lote')}: {'VIOLADA' if violado else 'ok'} -- {detalhe}")

    w("\n" + "-" * 96)
    w(f"FALSOS NEGATIVOS FORA DO ESCOPO ({len(fn_fora)}) -- lacuna de escopo, nao de deteccao:")
    w("-" * 96)
    contagem_fora = Counter(c["desc_falha"] for c in fn_fora)
    for desc, qtd in contagem_fora.most_common():
        w(f"  {qtd:>3}x  {desc}")
    w()
    w("NOTA: P30 e P60 (testes de pressao/vacuo) ANTES eram a maior lacuna de escopo (so tem TARGET na")
    w("receita). Agora estao cobertos por perda_P30/perda_P60 (TARGET = perda maxima, conforme o codigo")
    w("do CLP) -- ver monitor_core.check_perda_maxima.")

    w("\n" + "-" * 96)
    w(f"FALSOS POSITIVOS ({len(fp)}) -- monitor acusou algo que o equipamento nao viu:")
    w("-" * 96)
    w("CAUSA RAIZ dominante: janela violada por um PV lido como 0,00 quando o MIN da janela e")
    w("> 0 -- nao parece ser um valor medido de verdade, e sim o default de sensor/campo nao")
    w("preenchido de um ciclo que provavelmente nao rodou o teste de fato (varios com TEMPOTESTE")
    w("<= 0 ou muito baixo). Isto NAO e um bug de janela -- e um dado de entrada suspeito que o")
    w("equipamento mesmo assim rotulou como 'sem falha'. Nao alteramos a logica de janela para")
    w("'perdoar' zeros sem confirmar essa hipotese (evitar mascarar uma falha real de valor 0,00")
    w("legitimo, se algum dia existir); reportamos separado para investigacao.")
    w("-" * 96)
    fp_zero = []
    fp_real = []
    for c in fp:
        pv_c = parse_valores_pv(c["row"]["VALORES"])
        violadas_janela = [
            (prop, detalhe) for prop, (v, detalhe) in c["resultados"].items()
            if v and prop not in ("phi2", "phi5")
        ]
        fases_violadas = [
            {"phi1": "P80", "phi3": "P50"}.get(prop, prop.replace("janela_", "").replace("perda_", ""))
            for prop, _ in violadas_janela
        ]
        if fases_violadas and all(pv_c.get(f) == 0.0 for f in fases_violadas):
            fp_zero.append(c)
        else:
            fp_real.append(c)
    w(f"  {len(fp_zero)} FP com janela violada por PV=0,00 (provavel ciclo sem leitura real)")
    w(f"  {len(fp_real)} FP restantes (phi5 sozinha, ou janela com valor != 0)")
    w("\n  Amostra dos restantes (mais informativos -- valor != 0 ou so phi5):")
    for c in fp_real[: args.limite_listagem]:
        r = c["row"]
        w(f"  ID_RESULTADO={r['ID_RESULTADO']} proc={_NOME_PROCESSO[r['ID_PROCESSO']]} "
          f"DATAHORA={r['DATAHORATESTE']} ID_FALHA={r['ID_FALHA']} TEMPOTESTE={r['TEMPOTESTE']}s "
          f"(equipamento: sem falha)")
        for prop, (violado, detalhe) in c["resultados"].items():
            if violado:
                w(f"      {rotulo(prop, 'lote')}: VIOLADA -- {detalhe}")
    if len(fp_real) > args.limite_listagem:
        w(f"  ... e mais {len(fp_real) - args.limite_listagem} (aumentar --limite-listagem para ver todos).")

    # --- Fase 2: veredito de 4 valores (B4) por ciclo real (veredito.py); nao altera nenhum numero acima ---
    resumo_b4 = resumo_b4_lote({
        "TP": (True, tp), "FN": (True, fn), "FP": (True, fp), "TN": (True, tn),
        "ANOMALIA_ROTULAGEM": (True, anomalia_rotulagem), "INTERROMPIDO_OPERADOR": (False, interrompidos)})
    for _linha in linhas_b4(resumo_b4):
        w(_linha)
    grava_b4_lote(resumo_b4, args.saida, _NOME_PROCESSO)

    with open("relatorio_validacao_real.md", "w", encoding="utf-8") as f:
        f.write(f"# Relatorio de validacao contra dados reais -- receita {args.id_receita}\n\n")
        f.write("```\n")
        f.write("\n".join(linhas_relatorio))
        f.write("\n```\n")
    print("\n(relatorio tambem salvo em relatorio_validacao_real.md)")

    if args.com_baselines or args.data_corte or args.fracao_projeto is not None or args.auditoria or args.invalidos:
        import relatorios_lote
        relatorios_lote.gerar(args, args.sql)


if __name__ == "__main__":
    main()
