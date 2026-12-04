"""
automaton.py -- Modelo do automato da maquina de enchimento de fluido de freio (marca omitida) (receita "Recipe A").

SEQUENCIA ATIVA: GENERICA, DERIVADA DA RECEITA (nao hardcoded)
  A receita Recipe A (receita 13) ativa um subconjunto proprio das fases -- p.ex.
  mantem P60 (Teste de Vacuo) ATIVO e desativa P70/P85. Por isso "a sequencia
  ativa" NAO e uma lista fixa no codigo: `build_active_sequence()` monta a
  sequencia ativa de QUALQUER receita a partir dos flags ATIVO de
  `tab_receita_parametros` (ver receita_sql.sequencia_ativa_da_revisao).
  config.py faz isso uma vez ao carregar a receita corrente (monitor
  sintetico); receita_sql.py faz isso POR REVISAO (validacao contra dado real,
  onde revisoes diferentes podem ter conjuntos diferentes de fases ativas).

LACUNA CONHECIDA: a fonte (banco dump_sintetico.sql) indica que o automato completo da
maquina tem ATE 22 fases possiveis. Ate agora so temos codigo e descricao para
13 delas. NAO inventamos as outras ~9 -- isso seria fabricar dado que nao
temos. Quando mais fases forem identificadas, so adicionar ao enum Phase
abaixo (o resto do codigo -- monitor_core.py, monitor.py -- nao assume um
numero fixo de fases alem do NUM_PHASES desta lista).
"""

from enum import IntEnum


class Phase(IntEnum):
    """As fases HOJE conhecidas do automato da maquina (13; ver lacuna acima).

    IntEnum de proposito (nao Enum puro): na Fase 2 o nucleo de verificacao
    sera reescrito em C, onde cada fase e um inteiro. `int(Phase.P50) == 4`
    torna o mapeamento Python -> C trivial.

    A ordem dos valores segue a ordem fisica em que as fases apareceriam SE
    todas estivessem ativas -- ver CANONICAL_P_ORDER e build_active_sequence()
    para a ordem realmente usada por uma receita especifica.
    """

    STANDBY = 0
    TRANSIT = 1
    P20 = 2    # Pressurizacao
    P30 = 3    # Teste de Pressao
    P50 = 4    # Primeiro Vacuo
    P60 = 5    # Teste de Vacuo / Leak Test -- fase separada, ativa ou nao dependendo da receita
    P70 = 6    # Segundo Vacuo
    P80 = 7    # Carga
    P85 = 8    # Carga Final
    P90 = 9    # Teste Hidraulico
    P100 = 10  # Nivelamento
    P106 = 11  # Sangria
    PROCESS_END = 12


# Nome legivel de cada fase, em portugues, para relatorios.
PHASE_LABELS = {
    Phase.STANDBY: "Standby",
    Phase.TRANSIT: "Transito",
    Phase.P20: "Pressurizacao",
    Phase.P30: "Teste de Pressao",
    Phase.P50: "Primeiro Vacuo",
    Phase.P60: "Teste de Vacuo (Leak Test)",
    Phase.P70: "Segundo Vacuo",
    Phase.P80: "Carga",
    Phase.P85: "Carga Final",
    Phase.P90: "Teste Hidraulico",
    Phase.P100: "Nivelamento",
    Phase.P106: "Sangria",
    Phase.PROCESS_END: "Fim de Processo",
}

# Todas as fases conhecidas hoje (documentacao/generalidade -- outras receitas
# podem ativar um subconjunto diferente destas mesmas 13, ou fases ainda nao
# catalogadas). NUM_PHASES e o tamanho usado para os vetores de limite (T_max
# por fase) e para a guarda de limites em monitor_core.py.
ALL_KNOWN_PHASES = [
    Phase.STANDBY, Phase.TRANSIT, Phase.P20, Phase.P30, Phase.P50, Phase.P60,
    Phase.P70, Phase.P80, Phase.P85, Phase.P90, Phase.P100, Phase.P106,
    Phase.PROCESS_END,
]
NUM_PHASES = len(ALL_KNOWN_PHASES)

# Ordem CANONICA dos codigos de fase "P<numero>" (todas as fases numeradas
# conhecidas, na ordem fisica do processo, SEM STANDBY/TRANSIT/PROCESS_END --
# esses tres sempre abrem/fecham o ciclo, nunca sao "ativados/desativados"
# por receita). Usada para montar a sequencia ativa de QUALQUER receita a
# partir de quais fases tem ATIVO=1 -- ver build_active_sequence().
CANONICAL_P_ORDER = [
    Phase.P20, Phase.P30, Phase.P50, Phase.P60, Phase.P70,
    Phase.P80, Phase.P85, Phase.P90, Phase.P100,
]


def build_active_sequence(fases_ativas) -> list:
    """Monta STANDBY -> (fases de CANONICAL_P_ORDER que estao em
    `fases_ativas`, na ordem canonica) -> PROCESS_END.

    Generica: cada receita ativa um subconjunto proprio das fases (a Recipe A,
    por exemplo, mantem P60 ativo e desativa P70/P85). `fases_ativas` e
    qualquer iteravel de codigos de fase ativos (nomes de Phase, ex.
    {"P20", "P50", "P80"}).
    """
    ativos = set(fases_ativas)
    meio = [p for p in CANONICAL_P_ORDER if p.name in ativos]
    return [Phase.STANDBY, Phase.TRANSIT, *meio, Phase.PROCESS_END]


def expected_successor(phase: Phase, sequence: list) -> Phase:
    """Retorna a fase que DEVERIA vir logo depois de `phase` em `sequence`
    (uma sequencia ativa, ex. de build_active_sequence()). Fecha o ciclo: o
    sucessor da ultima fase da sequencia e a primeira."""
    idx = sequence.index(phase)
    return sequence[(idx + 1) % len(sequence)]


def phase_name(idx: int) -> str:
    """Nome (codigo) da fase a partir do indice inteiro (0..12)."""
    return Phase(idx).name


def phase_label(idx: int) -> str:
    """Nome legivel em portugues da fase a partir do indice inteiro."""
    return PHASE_LABELS[Phase(idx)]
