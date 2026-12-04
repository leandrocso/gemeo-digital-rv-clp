"""
plc_model.py -- MODELO DO CLP (passos, grafo de transicoes, timers), extraido do
programa do fabricante (projeto TIA "PROJ_CLP", S7-1200 CPU 1214C, firmware V4.2).

Para que serve: o banco (`tab_resultados`) NAO guarda timestamp por fase, entao
phi4 (duracao por fase) e phi6 (sequencia) nunca puderam ser avaliadas contra
o equipamento. O CLP, porem, executa uma MAQUINA DE ESTADOS conhecida: este
modulo a reproduz, para que um monitor ONLINE (ver online_monitor.py) possa
avaliar phi4 e phi6 sobre um FLUXO DE EVENTOS de passo, venha ele de onde vier
(captura passiva, log gravado pelo software do fabricante, simulador...).

--------------------------------------------------------------------------------
FONTE (tudo abaixo vem do codigo do CLP -- PDF "listagem_clp.pdf", 726 paginas)
--------------------------------------------------------------------------------
  - Sequencia do cabecote: FC1 (A0 = frontal, p.258-272), FC18 (A1 = traseira,
    p.600-614), FC19 (A2 = embreagem, fora do escopo do projeto).
  - O grafo foi extraido automaticamente das redes "PASSO nnn" (cada
    `A?_CAB_PASSO_xxx.TurnActive` e uma aresta nnn -> xxx) e conferido entre
    A0, A1 e A2: a estrutura e a mesma, com as diferencas listadas em
    ARESTAS_EXTRAS_POR_CIRCUITO.
  - Timers: constantes `T#...` das mesmas redes.
  - Publicacao ao PC: DB62 `DV_PLC_PC` -- `A*_PASSO` (Word) e `A*_STATUS`
    (0 repouso, 1 executando, 2 reprovado, 3 aprovado), `A*_FALHA_PROCESSO`,
    `A*_RESULT_PASSO_nnn` (valor ao vivo do passo). O passo e publicado por
    `TMR_DV_PASSO_DELAY` T#1s: a troca aparece no PC com ATE ~1 s de atraso e
    passos mais curtos que isso podem NAO aparecer (ATRASO_PUBLICACAO_S).

--------------------------------------------------------------------------------
O QUE ESTE MODULO NAO FAZ
--------------------------------------------------------------------------------
Nao le o CLP (nao ha comunicacao direta). Apenas descreve a maquina de estados
e deriva dela os parametros que o nucleo verificado (monitor_core) consome:
indices densos de passo, vetor de limites de duracao (phi4) e arestas validas
(phi6). Os numeros sao DECISOES DE ENGENHARIA onde dito (margens), e FATOS DO
CLP onde dito (grafo, timers).
"""

from __future__ import annotations

# Numero de cada passo do CLP (ordem do processo). 105, 106 e 132 existem no
# programa mas NUNCA sao ativados (ver PASSOS_NUNCA_ATIVADOS).
PASSOS = (0, 10, 15, 20, 30, 40, 42, 50, 60, 70, 72, 80, 85, 90, 100, 105, 106, 110, 120, 130, 132, 135)

# Indice denso (0..21) de cada passo -- o que o nucleo (monitor_core) enxerga
# como "estado". NUM_PASSOS = 22.
IDX = {p: i for i, p in enumerate(PASSOS)}
NUM_PASSOS = len(PASSOS)

NOMES = {
    0: "Inconsistencia", 10: "Repouso", 15: "Transito", 20: "Pressurizacao",
    30: "Teste de pressao", 40: "Despressurizacao", 42: "Aguardando liberacao vacuo",
    50: "Evacuacao", 60: "Teste de vacuo", 70: "Segundo vacuo",
    72: "Aguardando liberacao carga", 80: "Carga alta vazao", 85: "Carga baixa vazao",
    90: "Teste pressao hidraulica", 100: "Nivelamento", 105: "Retorno de nivelamento",
    106: "Sangria", 110: "Grava dados / aguarda ABS", 120: "Fim de processo",
    130: "Transito fim de processo (antegotejamento)", 132: "Repouso fim de processo (nao usado)",
    135: "Repouso fim de processo (limpeza)",
}

# O CLP tem o codigo destes passos, mas nenhuma rede ativa (`TurnActive`) leva
# a eles (132 esta marcado "NAO UTILIZADO" nos acionamentos). Se um destes
# aparecer no fluxo, e violacao de phi6.
PASSOS_NUNCA_ATIVADOS = frozenset({105, 106, 132})

# Passos que o PC pode NAO observar:
#  - 42 e 72 ("aguardando liberacao"): passam na hora quando a liberacao ja
#    existe (circuito unico); so ficam visiveis se houver espera real.
#  - passos DESATIVADOS na receita (ex. P70 e P85 na Recipe A): o CLP os "ativa" e
#    desativa no mesmo scan, e a publicacao leva 1 s -- nunca chegam ao PC.
PASSOS_SALTAVEIS_SEMPRE = frozenset({42, 72})

# Passos que a receita liga/desliga pelo campo ATIVO (P20..P100 do blob).
PASSOS_DE_RECEITA = (20, 30, 50, 60, 70, 80, 85, 90, 100)

# --------------------------------------------------------------------------- #
# GRAFO DE TRANSICOES (A0 = frontal; A1 = traseira com as extras abaixo)       #
# --------------------------------------------------------------------------- #
# Arestas do FLUXO NOMINAL (ciclo aprovado).
ARESTAS_NOMINAIS = (
    (10, 15), (15, 20), (20, 30), (30, 40), (40, 42), (42, 50), (50, 60), (60, 70),
    (70, 72), (72, 80), (80, 85), (85, 90), (90, 100), (100, 110), (110, 120),
    (120, 130), (130, 135), (135, 10),
)

# Arestas de DESVIO: falha de processo (limite violado, tempo excedido) ou parada
# do operador (BPC1). Falha em QUALQUER passo desvia para P40 (despressurizar) e
# dai para P100/P110 (nivelar/gravar) -- por isso o aborto e um caminho LEGITIMO.
ARESTAS_DESVIO = (
    (0, 10), (0, 110),            # inconsistencia: maquina ok -> repouso; senao aborta p/ gravar
    (15, 10),                      # cancelou no transito
    (20, 40), (50, 40), (60, 40), (70, 40),   # falha/parada -> despressuriza
    (100, 40),                     # falha/parada no nivelamento
    (40, 100), (40, 110),          # depois de despressurizar: nivela ou grava direto
    (42, 100), (72, 100),          # parada do operador (BPC1, codigo 43) nas esperas; NAO ha timeout (ver abaixo)
    (80, 100), (85, 100), (90, 100),   # falha/parada na carga e no teste hidraulico
    (120, 15),                     # ciclo reprovado: volta ao transito
)

# EMERGENCIA (validado no codigo C traduzido do CLP, rede "PASSO 000 - INCONSISTENCIA", blocks.c linha 4233): com MAQUINA_OK = 0
# (emergencia, falha de equipamento) o CLP vai de QUALQUER passo ativavel ao passo 0 -- se o passo atual e <= 15 e tambem se e > 15
# (o ramo que iria a P110 com a falha 10 esta barrado por uma constante FALSE: `0 -> 110` acima e codigo morto). Depois do reset, 0 -> 10.
PASSOS_ATIVAVEIS = tuple(p for p in PASSOS if p not in PASSOS_NUNCA_ATIVADOS)
ARESTAS_EMERGENCIA = tuple((p, 0) for p in PASSOS_ATIVAVEIS if p != 0)

# Diferencas por circuito, EXTRAIDAS do CLP (rede "PASSO 080" e "PASSO 120" de
# A1, p.600-614): a traseira tem o modo SANGRIA (HABILITA_SANGRIA/SANGRIA_STARTED).
ARESTAS_EXTRAS_POR_CIRCUITO = {
    "frontal": (),
    "traseira": ((80, 90), (120, 80)),   # sangria: pula a carga baixa / refaz a carga
}

CIRCUITO_CLP = {"frontal": "A0", "traseira": "A1"}

# --------------------------------------------------------------------------- #
# TIMERS (duracao esperada de cada passo)                                      #
# --------------------------------------------------------------------------- #
# Passos cujo tempo vem da RECEITA (campo TEMPO; P100_TEMPO em ms).
# Passos com timer FIXO no programa (constantes `T#..` do CLP):
TIMER_FIXO_S = {
    40: 5.0,     # despressurizacao T#5s (A2: T#10s)
    110: 2.0,    # grava dados T#2s
    120: 5.0,    # fim de processo T#5s
    130: 15.0,   # antegotejamento T#15s
    135: 3.0,    # limpeza T#3s
}
# P72: NAO e timeout. E um TON de 10 s (A0_DELAY_STEP72) que, ao terminar, AVANCA para o passo 80 (no processo duplo espera tambem o timer do
# A1); o codigo 43 e escrito pelo botao de parada do operador (BPC1), nao pelo tempo (codigo C traduzido, blocks.c linha 4803). O valor de 10 s
# continua sendo o prazo esperado do passo para o phi8.
TIMEOUT_ESPERA_S = {72: 10.0}
# Sem limite no programa (esperam o operador/mecanica): 0, 10, 15, 42.
# P120 entra aqui desde a validacao pelo codigo C traduzido: depois do timer de 5 s o passo ESPERA a confirmacao do operador (BIC1) para ir ao 130.
PASSOS_SEM_LIMITE = frozenset({0, 10, 15, 42, 120})

# DECISOES DE ENGENHARIA NOSSAS (nao do CLP):
MARGEM_PHI4 = 1.20            # +20% sobre o tempo esperado (mesma margem do phi4 sintetico)
ATRASO_PUBLICACAO_S = 1.0     # TMR_DV_PASSO_DELAY do CLP -- folga somada ao limite
LIMITE_SEM_PRAZO = 1.0e9      # "sem limite" no vetor de t_max do nucleo


def tempo_esperado_s(passo: int, parametros: dict | None) -> float | None:
    """Duracao ESPERADA do passo (s): TEMPO da receita (P100 em ms), timer fixo
    do CLP, timeout de espera, ou None se o passo nao tem prazo. `parametros` e o
    dict fase->campo->valor de receita_sql (revisao do ciclo)."""
    if passo in PASSOS_SEM_LIMITE or passo in PASSOS_NUNCA_ATIVADOS:
        return None
    if passo in TIMER_FIXO_S:
        return TIMER_FIXO_S[passo]
    if passo in TIMEOUT_ESPERA_S:
        return TIMEOUT_ESPERA_S[passo]
    if passo in PASSOS_DE_RECEITA and parametros is not None:
        info = parametros.get(f"P{passo}")
        if info and info.get("tempo") is not None:
            return info["tempo"] / 1000.0 if passo == 100 else float(info["tempo"])
    return None


def vetor_t_max(parametros: dict | None, margem: float = MARGEM_PHI4,
                atraso: float = ATRASO_PUBLICACAO_S) -> list:
    """Vetor de NUM_PASSOS limites de duracao (s) indexado por IDX[passo] -- o
    formato que monitor_core.check_phi4_duracao_fases consome.

        t_max = tempo_esperado x margem + atraso_de_publicacao     (com prazo)
        t_max = LIMITE_SEM_PRAZO                                    (sem prazo)
    """
    v = [LIMITE_SEM_PRAZO] * NUM_PASSOS
    for p in PASSOS:
        t = tempo_esperado_s(p, parametros)
        if t is not None:
            v[IDX[p]] = t * margem + atraso
    return v


def passos_ativos(parametros: dict | None) -> frozenset:
    """Passos de receita ATIVOS na revisao `parametros` (campo ATIVO=1). Sem
    `parametros`, assume todos ativos."""
    if parametros is None:
        return frozenset(PASSOS_DE_RECEITA)
    return frozenset(p for p in PASSOS_DE_RECEITA if parametros.get(f"P{p}", {}).get("ativo", 0) == 1)


def arestas_clp(circuito: str, com_emergencia: bool = True) -> frozenset:
    """Arestas (a, b) do programa do CLP para o circuito, SEM fechar sobre passos
    saltaveis (ver arestas_observaveis). `com_emergencia=False` devolve so as arestas das redes "PASSO nnn" (nominais, desvio e as
    extras do circuito: 33 no frontal e 35 no traseiro), que e o que a listagem impressa e o codigo C mostram rede a rede."""
    if circuito not in CIRCUITO_CLP:
        raise ValueError(f"circuito desconhecido: {circuito!r}")
    base = frozenset(ARESTAS_NOMINAIS) | frozenset(ARESTAS_DESVIO) | frozenset(ARESTAS_EXTRAS_POR_CIRCUITO[circuito])
    return base | frozenset(ARESTAS_EMERGENCIA) if com_emergencia else base


def _fecha_sobre_saltaveis(base, saltaveis):
    """Fecho das arestas `base` atravessando passos `saltaveis`: se a -> s1 -> ... -> c
    com todo s_i saltavel, entao (a, c) tambem e observavel."""
    sucessores = {}
    for a, b in base:
        sucessores.setdefault(a, set()).add(b)
    out = set(base)
    for a in PASSOS:
        vistos = set()
        pilha = list(sucessores.get(a, ()))
        while pilha:
            b = pilha.pop()
            if b in vistos:
                continue
            vistos.add(b)
            out.add((a, b))
            if b in saltaveis:
                pilha.extend(sucessores.get(b, ()))
    return out


def _saltaveis(parametros):
    return set(PASSOS_SALTAVEIS_SEMPRE) | (set(PASSOS_DE_RECEITA) - passos_ativos(parametros))


def arestas_observaveis(circuito: str, parametros: dict | None = None) -> list:
    """Arestas (a, b) que o PC pode OBSERVAR numa execucao legitima: o grafo do
    CLP FECHADO sobre os passos saltaveis (42, 72 e os passos de receita
    desativados) -- se P70 esta desativado, 60 -> 70 -> 72 -> 80 aparece no PC
    como 60 -> 80. Lista ordenada de pares de PASSOS (nao de indices).

    Passo de receita DESATIVADO nao deve aparecer no fluxo: se o PC o observa
    (>= 1 s), o CLP esta fora da receita -- violacao de phi6. So ficam as
    arestas de fechamento que o ATRAVESSAM sem parar nele."""
    out = _fecha_sobre_saltaveis(arestas_clp(circuito), _saltaveis(parametros))
    desativados = set(PASSOS_DE_RECEITA) - passos_ativos(parametros)
    out = {(a, b) for a, b in out if a not in desativados and b not in desativados}
    return sorted(out)


def arestas_nominais_observaveis(circuito: str, parametros: dict | None = None) -> frozenset:
    """Arestas observaveis do FLUXO NOMINAL (mesmo fecho de arestas_observaveis,
    so sobre ARESTAS_NOMINAIS) -- o que NAO esta aqui e desvio (falha/aborto)."""
    out = _fecha_sobre_saltaveis(set(ARESTAS_NOMINAIS), _saltaveis(parametros))
    desativados = set(PASSOS_DE_RECEITA) - passos_ativos(parametros)
    return frozenset((a, b) for a, b in out if a not in desativados and b not in desativados)


def arestas_para_nucleo(circuito: str, parametros: dict | None = None):
    """(edge_from, edge_to) como listas de INDICES densos, prontas para
    monitor_core.check_transicoes_validas."""
    pares = arestas_observaveis(circuito, parametros)
    return [IDX[a] for a, _ in pares], [IDX[b] for _, b in pares]


def eh_nominal(a: int, b: int) -> bool:
    """True se a aresta a->b faz parte do FLUXO NOMINAL (as demais sao desvios)."""
    return (a, b) in set(ARESTAS_NOMINAIS)


# Codigos de falha "PROCESSO INTERROMPIDO" (final 2): o operador apertou BPC1.
# (Derivados da DESCRICAO em tab_falhas_processo -- ver validar_dados_reais.eh_interrupcao;
# aqui a lista e so para o monitor online, que nao le o banco.)
CODIGOS_INTERRUPCAO_OPERADOR = frozenset({22, 32, 42, 43, 52, 62, 72, 82, 87, 92, 102, 112})   # 43: BPC1 em P42 e P72 (codigo C traduzido)
CODIGO_TEMPO_EXCEDIDO_CARGA = 83


ESPERA_P42_PADRAO_S = 15.0    # DECISAO NOSSA: o CLP nao limita P42 (aguarda liberacao do vacuo)


def t_ciclo_max_analitico(parametros: dict | None, espera_42_s: float = ESPERA_P42_PADRAO_S,
                          margem: float = MARGEM_PHI4) -> float:
    """Limite ANALITICO do trecho P20 -> P110 (entrada em P20 ate entrada em P110),
    derivado dos timers do CLP: soma dos tempos esperados dos passos do fluxo
    nominal (P20..P100 ativos + P40 fixo) + esperas (P42 por nossa conta, P72 pelo
    T#10s do CLP), vezes a margem. Serve de alternativa ao T_ciclo_max
    calibrado empiricamente de validar_dados_reais.py (os dois sao comparados em
    validar_modelo_clp.py)."""
    ativos = passos_ativos(parametros)
    soma = 0.0
    for p in (20, 30, 40, 50, 60, 70, 80, 85, 90, 100):
        if p in PASSOS_DE_RECEITA and p not in ativos:
            continue
        t = tempo_esperado_s(p, parametros)
        if t is not None:
            soma += t
    soma += espera_42_s + TIMEOUT_ESPERA_S[72]
    return soma * margem
