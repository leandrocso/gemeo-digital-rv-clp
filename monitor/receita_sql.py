"""
receita_sql.py -- Le tab_receita_parametros do banco real e monta limiares
DINAMICOS por revisao (ID_RECEITA_PARAMETRO), em vez de usar sempre a
revisao ATIVO=1 de hoje (config_receitaXX.json).

Por que isso existe: validar o monitor contra o HISTORICO de tab_resultados
exige saber, PARA CADA CICLO, quais eram os limiares MIN/ALVO/MAX/TEMPO e
quais FASES ESTAVAM ATIVAS naquele momento -- tab_receita_parametros guarda
MULTIPLAS revisoes ao longo do tempo (326 revisoes so para a receita 13
"Recipe A"; so a mais recente de cada circuito tem ATIVO=1). Assumir que a
revisao de hoje valeu sempre seria um erro de validacao -- e de fato os
dados reais mostram receitas mudando no meio do historico.

tab_resultados.ID_PARAMETRO e a FK exata para
tab_receita_parametros.ID_RECEITA_PARAMETRO -- e o elo que fecha essa conta:
para cada linha de tab_resultados, `carregar_limiares(indice, ID_PARAMETRO)`
devolve os limiares que valiam NAQUELE ciclo especifico.

GENERALIZACAO: "quais fases estao ativas" e um dado POR REVISAO, no campo ATIVO de cada fase (`P20_ATIVO_X`, ..., `P100_ATIVO_X`),
nao uma lista fixa no codigo. `sequencia_ativa_da_revisao()` e
`fases_com_janela()` abaixo leem isso diretamente da revisao, em vez de
assumir um subconjunto fixo de fases.
"""

from __future__ import annotations

import re

from automaton import CANONICAL_P_ORDER, build_active_sequence
from sql_dump_reader import DumpFile

_TOKEN_RE = re.compile(r"([A-Z]+\d+)_([A-Z_]+)_(\d)=([A-Z]):([^}]*)")

# Fases cujo valor observado (PV) NAO deve ser usado numa checagem generica de
# janela, mesmo quando a receita define MIN/MAX para elas -- P100 (Nivelamento)
# tem MIN/MAX na receita, mas o PV NUNCA e gravado em tab_resultados (ver
# README, "phi2 -- de janela de valor a verificacao estrutural"; phi2 usa
# ID_FALHA em vez de janela por causa disso).
FASES_SEM_JANELA_AVALIAVEL = {"P100"}

# Fases de teste de estanqueidade: o CLP usa o TARGET (`DESEJADO`) como PERDA
# MAXIMA tolerada, calculada em relacao a leitura de inicio do passo (ver
# monitor_core.check_perda_maxima). Sao fases com TARGET e SEM MIN/MAX.
FASES_COM_LIMITE_DE_PERDA = ("P30", "P60")


def parse_parametros_blob(blob: str, processo) -> dict:
    """Converte o texto bruto do campo PARAMETROS (`{P50_MIN_1=R:0,60}...`)
    num dict {fase: {campo: valor}}, so para os tokens cujo sufixo de
    processo bate com `processo` (str ou int, "1"/"2"/"3"). Ha uma
    peculiaridade CONHECIDA nos dados: os tokens de P106 as vezes usam
    sufixo "_1" mesmo dentro de um blob de outro processo -- filtrar por
    processo evita misturar isso (nao usamos P106 em nenhuma propriedade,
    entao o efeito pratico e so ignorar esses tokens).

    Tipos do dado bruto: B (bit) e I (inteiro) viram int; R (real) vira
    float, tratando a virgula decimal (`"0,60"` -> `0.60`) usada pelo sistema.
    """
    out: dict = {}
    for fase, campo, proc_suf, tipo, valor_bruto in _TOKEN_RE.findall(blob):
        if proc_suf != str(processo):
            continue
        campo = campo.lower()
        if tipo == "R":
            valor = float(valor_bruto.replace(",", "."))
        else:
            valor = int(valor_bruto)
        out.setdefault(fase, {})[campo] = valor
    return out


def construir_indice_receita_parametros(dump: DumpFile, id_receita=None) -> dict:
    """Le tab_receita_parametros (opcionalmente so uma receita) e devolve

        {id_receita_parametro (int): {
            "id_receita": int, "id_processo": str, "ativo": int,
            "parametros": {fase: {campo: valor}},
        }}

    `dump`: um sql_dump_reader.DumpFile ja aberto (reusar a mesma instancia
    entre varias tabelas evita reler o arquivo do disco a cada chamada --
    importa num dump de dezenas de MB). Chamar UMA VEZ por sessao de
    validacao (nao por linha de tab_resultados) -- e um dicionario pequeno
    (1923 revisoes no total no dump inteiro, 326 so para a receita 13).
    """
    filtro = None
    if id_receita is not None:
        alvo = str(id_receita)
        filtro = lambda campos: campos[1] == alvo  # noqa: E731

    linhas = dump.ler_tabela("tab_receita_parametros", filtro=filtro)

    indice = {}
    for id_rp, id_receita_linha, id_processo, parametros_blob, ativo in linhas:
        indice[int(id_rp)] = {
            "id_receita": int(id_receita_linha),
            "id_processo": id_processo,
            "ativo": int(ativo),
            "parametros": parse_parametros_blob(parametros_blob, id_processo),
        }
    return indice


def carregar_limiares(indice: dict, id_parametro):
    """Devolve os limiares (dict fase->campo->valor) da revisao `id_parametro`
    (== tab_resultados.ID_PARAMETRO daquele ciclo), ou None se a revisao nao
    estiver no indice (ex. removida do historico, ou de outra receita)."""
    entrada = indice.get(int(id_parametro))
    if entrada is None:
        return None
    return entrada["parametros"]


def sequencia_ativa_da_revisao(parametros: dict) -> list:
    """Sequencia ativa (STANDBY..PROCESS_END) desta revisao especifica,
    derivada dos flags ATIVO de cada fase -- nao e uma lista fixa
    no codigo. Fases sem campo `ativo`
    no blob (ex. P106, que nao tem `_ATIVO`) sao tratadas como inativas.
    Ver automaton.build_active_sequence().
    """
    ativos = [fase for fase, campos in parametros.items() if campos.get("ativo", 0) == 1]
    return build_active_sequence(ativos)


def fases_com_janela(parametros: dict, excluir=FASES_SEM_JANELA_AVALIAVEL) -> list:
    """Codigos de fase, na ordem canonica, que (a) estao ATIVAS nesta revisao
    e (b) tem MIN e MAX definidos -- portanto sao candidatas a uma checagem
    G(estado=fase -> min <= valor < max). Fases so com TARGET (P30, P60) NAO
    entram aqui -- elas tem um limite de PERDA MAXIMA (ver
    fases_com_perda_maxima). `excluir` tira fases que tem MIN/MAX na receita mas cujo PV nunca
    e gravado (P100 -- ver FASES_SEM_JANELA_AVALIAVEL)."""
    out = []
    for phase in CANONICAL_P_ORDER:
        info = parametros.get(phase.name)
        if not info or info.get("ativo", 0) != 1:
            continue
        if phase.name in excluir:
            continue
        if "min" in info and "max" in info:
            out.append(phase.name)
    return out


def fases_com_perda_maxima(parametros: dict) -> list:
    """Fases de teste de estanqueidade (P30, P60) ATIVAS nesta revisao e com
    TARGET definido -- candidatas a `G(estado=fase -> perda <= TARGET)` (ver
    monitor_core.check_perda_maxima e receita_sql.FASES_COM_LIMITE_DE_PERDA)."""
    out = []
    for fase in FASES_COM_LIMITE_DE_PERDA:
        info = parametros.get(fase)
        if not info or info.get("ativo", 0) != 1:
            continue
        if "target" in info:
            out.append(fase)
    return out


MARGEM_PADRAO_MONITOR = 1.20  # decisao de engenharia nossa, nao da receita


def calcular_t_ciclo_max(parametros: dict, margem: float = MARGEM_PADRAO_MONITOR):
    """T_ciclo_max (phi5) PARA UMA REVISAO ESPECIFICA de `parametros` -- soma
    os tempos de TODAS as fases ATIVAS nessa revisao (qualquer fase de
    CANONICAL_P_ORDER que estiver com ATIVO=1 -- na Recipe A isso inclui P60) e aplica a margem de
    engenharia (default +20%, NAO da receita). Devolve None se nenhuma fase
    ativa tiver TEMPO (revisao incompleta / nao encontrada).

    P100_TEMPO e a UNICA que vem em MILISSEGUNDOS na receita -- peculiaridade
    confirmada na Recipe A, frontal e traseira (as demais estao em segundos
    direto). Ver README.
    """
    soma = 0.0
    achou_alguma = False
    for phase in CANONICAL_P_ORDER:
        info = parametros.get(phase.name)
        if not info or info.get("ativo", 0) != 1:
            continue
        tempo = info.get("tempo")
        if tempo is None:
            continue
        if phase.name == "P100":
            tempo = tempo / 1000.0  # peculiaridade confirmada: P100_TEMPO esta em ms
        soma += tempo
        achou_alguma = True
    if not achou_alguma:
        return None
    return soma * margem
