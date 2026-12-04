"""
scenarios.py -- Gerador de traces sinteticos para a receita 13 "Recipe A".

Gera, para CADA circuito ("frontal" e "traseira", que tem limiares diferentes):
  - 1 trace NOMINAL;
  - 1 trace com violacao de phi1 (janela de P80 - Carga);
  - 1 trace com violacao de phi2 (equipamento reporta falha de nivelamento);
  - 1 trace com violacao de phi3 (janela de P50 - Primeiro Vacuo);
  - 1 trace com violacao de janela_P20 (Pressurizacao) -- fase nova coberta
    pela generalizacao (ver monitor.py);
  - 1 trace com violacao de janela_P90 (Teste Hidraulico) -- idem;
  - 1 trace com violacao de perda_P30 (teste de pressao perde mais que o
    TARGET -- ver monitor_core.check_perda_maxima);
  - 1 trace com violacao de perda_P60 (teste de vacuo perde mais que o TARGET);
  - 1 trace com violacao de phi4 (fase alem do tempo maximo);
  - 1 trace com violacao ESTRUTURAL (uma fase nunca conclui -> ciclo trava),
    que dispara phi4 + phi5 + phi6 ao mesmo tempo.
  - 1 trace NOMINAL de fronteira (perda == TARGET em P30/P60: fronteira
    fechada, nao deve violar).
Total: 2 circuitos x 11 cenarios = 22 traces.

Mais um cenario BONUS, independente de circuito, que testa especificamente a
regra "fase desativada aparecendo e uma divergencia estrutural" (ver
config_receita13.json / monitor.py phi6) -- usa P70, que e a fase desativada
nesta receita (P60 NAO serve para esse papel: na Recipe A ele esta ATIVO).

Todos os traces seguem SO a sequencia ativa da receita 13:
    STANDBY -> TRANSIT -> P20 -> P30 -> P50 -> P60 -> P80 -> P90 -> P100 -> PROCESS_END
(P60 faz parte da sequencia ativa da Recipe A.)

Esta e a parte "pythonica" do projeto e NAO sera convertida para C.
"""

from __future__ import annotations

from automaton import Phase
from trace_format import PhaseRecord, Trace

# Sequencia ativa da receita 13 "Recipe A" (mesma para frontal e traseira). Em
# codigo de producao real isto viria de config.load_circuit_config(...).active_sequence;
# aqui e literal por simplicidade -- os cenarios sao independentes do JSON de
# proposito (mesmo padrao das versoes anteriores).
ACTIVE_SEQUENCE_RECIPE_A = [
    Phase.STANDBY, Phase.TRANSIT, Phase.P20, Phase.P30, Phase.P50,
    Phase.P60, Phase.P80, Phase.P90, Phase.P100, Phase.PROCESS_END,
]

# --------------------------------------------------------------------------- #
# Duracao nominal de cada fase ativa (s), usada para MONTAR os traces.        #
# P20/P30/P50/P60/P80/P90/P100 vem da receita 13 (campo TEMPO, ja convertido  #
# de ms p/ s -- fonte: banco dump_sintetico.sql, ID_PARAMETRO 1923/1921).             #
# STANDBY/TRANSIT/PROCESS_END nao sao cobertos pela receita e continuam com   #
# placeholders genericos ficticios. Estes valores tem de ficar <=             #
# t_max_por_fase de config_receita13.json, senao o cenario nominal dispara   #
# phi4.                                                                       #
# --------------------------------------------------------------------------- #
_DURACAO_NOMINAL_S = {
    "STANDBY": 3.0,       # placeholder generico ficticio
    "TRANSIT": 4.0,       # placeholder generico ficticio
    "P20": 10.0,          # receita 13 (TEMPO = 10000 ms)
    "P30": 5.0,           # receita 13 (TEMPO = 5000 ms)
    "P50": 60.0,          # receita 13 (TEMPO = 60000 ms)
    "P60": 3.0,           # receita 13 (TEMPO = 3000 ms) -- NOVO: P60 ativo nesta receita
    "P80": 45.0,          # receita 13 (TEMPO = 45000 ms)
    "P90": 3.0,           # receita 13 (TEMPO = 3000 ms)
    "P100": 6.0,          # receita 13 (TEMPO = 6000 ms)
    "PROCESS_END": 2.0,   # placeholder generico ficticio
}
# Soma das fases automatizadas P20..P100 = 132 s (bate com o calculo de
# T_ciclo_max = 132 x 1,20 = 158,4 s em config_receita13.json). STANDBY(3) +
# TRANSIT(4) ficam fora dessa soma -- nao contam para phi5 (ver monitor_core.py).

# --------------------------------------------------------------------------- #
# Valor nominal (mbar) de cada fase ativa, por circuito -- usamos o ALVO da   #
# receita. P20/P50/P80/P90 sao verificados por janela (phi1/phi3/janela_P20/  #
# janela_P90). P30/P60 guardam a PERDA (delta) do teste de estanqueidade e    #
# sao verificados por perda_P30/perda_P60 (limite = TARGET da receita; o      #
# nominal aqui e uma perda pequena, bem abaixo do limite). P100 tem MIN/MAX   #
# mas o PV nunca e gravado pelo equipamento real (ver README) e recebe so um  #
# valor plausivel para o trace ficar coerente.                                #
# --------------------------------------------------------------------------- #
_VALOR_NOMINAL_MBAR = {
    "frontal": {"P20": 2.00, "P30": 0.10, "P50": 3.00, "P60": 0.10, "P80": 80.00, "P90": 3.50, "P100": 0.50},
    "traseira": {"P20": 2.00, "P30": 0.10, "P50": 3.00, "P60": 0.10, "P80": 80.00, "P90": 2.00, "P100": 0.10},
}

# Limites MAX das janelas formais por circuito, so para os cenarios de
# violacao saberem quanto exceder (duplicam config_receita13.json de
# proposito -- os cenarios sinteticos sao independentes da config, como nas
# versoes anteriores).
_MAX_P20_MBAR = {"frontal": 5.00, "traseira": 3.00}
_MAX_P50_MBAR = {"frontal": 7.00, "traseira": 6.00}
_MAX_P80_MBAR = {"frontal": 200.00, "traseira": 200.00}
_MAX_P90_MBAR = {"frontal": 7.50, "traseira": 6.00}
# Perda maxima (TARGET da receita) de P30 e P60 por circuito.
_PERDA_MAX_P30_MBAR = {"frontal": 0.50, "traseira": 1.00}
_PERDA_MAX_P60_MBAR = {"frontal": 1.00, "traseira": 1.00}

# Codigo de ID_FALHA que o equipamento usa para "falha de nivelamento" em
# cada circuito (tab_falhas_processo; mesmo CODIGO=102, id diferente por
# processo -- vale para qualquer receita, nao e especifico da 13). Usado
# pelo cenario de violacao de phi2.
_CODIGO_FALHA_NIVELAMENTO = {"frontal": 30, "traseira": 70}


def _build_records(circuito, dur_overrides=None, valor_overrides=None, stall_phase=None):
    """Monta a lista de PhaseRecord da sequencia ativa da receita 13.

    circuito         : "frontal" ou "traseira" -- define os valores nominais mbar
    dur_overrides    : {nome_fase: duracao_s}      -- altera a duracao de fases (phi4)
    valor_overrides  : {nome_fase: valor_mbar}      -- forca violacao de janela
    stall_phase      : nome de uma fase que TRAVA -- o trace termina nela, sem
                       timestamp_saida e sem as fases seguintes (falha estrutural)
    """
    dur_overrides = dur_overrides or {}
    valor_overrides = valor_overrides or {}
    valores_nominais = _VALOR_NOMINAL_MBAR[circuito]
    records = []
    t = 0.0
    for phase in ACTIVE_SEQUENCE_RECIPE_A:
        name = phase.name
        dur = dur_overrides.get(name, _DURACAO_NOMINAL_S[name])
        valor = valor_overrides.get(name, valores_nominais.get(name, 0.0))

        if stall_phase is not None and name == stall_phase:
            # A fase entra mas nunca sai; o ciclo nao continua.
            records.append(PhaseRecord(name, t, None, valor))
            return records

        records.append(PhaseRecord(name, t, t + dur, valor))
        t += dur
    return records


# ========================================================================= #
# Cenarios por circuito                                                      #
# ========================================================================= #
def cenario_nominal(circuito: str) -> Trace:
    """Tudo dentro dos limites -- nenhuma propriedade deve ser violada."""
    return Trace(_build_records(circuito), circuito, f"Nominal ({circuito}) -- sem falhas")


def cenario_viola_phi1(circuito: str) -> Trace:
    """P80 (Carga) acima do MAX da janela deste circuito."""
    maximo = _MAX_P80_MBAR[circuito]
    valor = maximo + 20.0
    ov = {"P80": valor}
    return Trace(
        _build_records(circuito, valor_overrides=ov),
        circuito,
        f"Viola phi1 ({circuito}) -- P80 = {valor:.1f} mbar (> {maximo:.1f})",
    )


def cenario_viola_phi2(circuito: str) -> Trace:
    """Equipamento reporta o codigo de falha de nivelamento deste circuito.

    phi2 e REDESENHADA (ver README, secao "phi2 -- de janela de valor a
    verificacao estrutural"): o valor bruto de P100 nunca e gravado pelo
    equipamento real, entao este cenario nao mexe em nenhum valor_mbar --
    ele simula o equipamento reportando ID_FALHA = codigo de nivelamento
    daquele circuito, que e o que phi2 checa agora.
    """
    codigo = _CODIGO_FALHA_NIVELAMENTO[circuito]
    return Trace(
        _build_records(circuito),
        circuito,
        f"Viola phi2 ({circuito}) -- equipamento reporta ID_FALHA={codigo} (falha de nivelamento)",
        id_falha_relatada=codigo,
    )


def cenario_viola_phi3(circuito: str) -> Trace:
    """P50 (Primeiro Vacuo) acima do MAX da janela deste circuito."""
    maximo = _MAX_P50_MBAR[circuito]
    valor = maximo + 1.0
    ov = {"P50": valor}
    return Trace(
        _build_records(circuito, valor_overrides=ov),
        circuito,
        f"Viola phi3 ({circuito}) -- P50 = {valor:.1f} mbar (> {maximo:.1f})",
    )


def cenario_viola_janela_p20(circuito: str) -> Trace:
    """P20 (Pressurizacao) acima do MAX da janela deste circuito.

    P20 tem MIN/MAX na receita Recipe A e e coberta pela checagem generica de
    janela (`janela_P20`, ver monitor.py) -- nao tem phi formal dedicada.
    """
    maximo = _MAX_P20_MBAR[circuito]
    valor = maximo + 2.0
    ov = {"P20": valor}
    return Trace(
        _build_records(circuito, valor_overrides=ov),
        circuito,
        f"Viola janela_P20 ({circuito}) -- P20 = {valor:.1f} mbar (> {maximo:.1f})",
    )


def cenario_viola_janela_p90(circuito: str) -> Trace:
    """P90 (Teste Hidraulico) acima do MAX da janela deste circuito. NOVO
    nesta migracao -- mesma logica de janela_P20."""
    maximo = _MAX_P90_MBAR[circuito]
    valor = maximo + 1.0
    ov = {"P90": valor}
    return Trace(
        _build_records(circuito, valor_overrides=ov),
        circuito,
        f"Viola janela_P90 ({circuito}) -- P90 = {valor:.1f} mbar (> {maximo:.1f})",
    )


def cenario_viola_perda_p30(circuito: str) -> Trace:
    """P30 (Teste de Pressao) perde mais que o TARGET da receita (limite
    FECHADO: so `perda > TARGET` viola). Ver monitor_core.check_perda_maxima."""
    limite = _PERDA_MAX_P30_MBAR[circuito]
    valor = limite + 0.50
    return Trace(
        _build_records(circuito, valor_overrides={"P30": valor}),
        circuito,
        f"Viola perda_P30 ({circuito}) -- perda de pressao = {valor:.2f} mbar (> {limite:.2f})",
    )


def cenario_viola_perda_p60(circuito: str) -> Trace:
    """P60 (Teste de Vacuo) perde mais que o TARGET da receita -- o caso que
    antes era a maior lacuna de escopo (43 dos 45 FN fora de escopo)."""
    limite = _PERDA_MAX_P60_MBAR[circuito]
    valor = limite + 0.50
    return Trace(
        _build_records(circuito, valor_overrides={"P60": valor}),
        circuito,
        f"Viola perda_P60 ({circuito}) -- perda de vacuo = {valor:.2f} mbar (> {limite:.2f})",
    )


def cenario_perda_no_limite(circuito: str) -> Trace:
    """P30 e P60 com perda EXATAMENTE igual ao TARGET: fronteira FECHADA, nao
    viola (diferente do MAX das janelas, que e aberto). NOMINAL -- nenhuma
    propriedade deve ser violada."""
    ov = {"P30": _PERDA_MAX_P30_MBAR[circuito], "P60": _PERDA_MAX_P60_MBAR[circuito]}
    return Trace(
        _build_records(circuito, valor_overrides=ov),
        circuito,
        f"Perda no limite ({circuito}) -- P30/P60 == TARGET (fronteira fechada, nao viola)",
    )


def cenario_viola_phi4(circuito: str) -> Trace:
    """P50 demora 80 s -- acima do T_max de 72 s (nominal 60 s x 1,20).

    As demais fases ficam nominais, entao o trecho automatizado (152 s)
    continua abaixo de T_ciclo_max (158,4 s): SO phi4 dispara, phi5 nao.
    """
    ov = {"P50": 80.0}
    return Trace(
        _build_records(circuito, dur_overrides=ov),
        circuito,
        f"Viola phi4 ({circuito}) -- P50 dura 80 s (limite 72 s = receita 60 s +20%)",
    )


def cenario_viola_estrutural(circuito: str) -> Trace:
    """P50 entra e nunca sai: ciclo travado.

    P50 e a fase mais longa (60 s) e a que embute o teste de vazamento --
    simula tematicamente a falha real de comunicacao (K-bus) que motivou o
    projeto. Dispara phi4 (fase sem saida), phi5 (PROCESS_END nunca atingido
    apos P20) e phi6 (trace incompleto em relacao a sequencia ativa).
    """
    recs = _build_records(circuito, stall_phase="P50")
    return Trace(
        recs, circuito, f"Viola estrutural ({circuito}) -- ciclo trava em P50 (fase nunca conclui)"
    )


# Lista central por circuito: (id_curto, funcao_geradora, ids_de_propriedade_esperados_violados)
def cenarios_do_circuito(circuito: str):
    return [
        ("nominal", lambda: cenario_nominal(circuito), []),
        ("phi1", lambda: cenario_viola_phi1(circuito), ["phi1"]),
        ("phi2", lambda: cenario_viola_phi2(circuito), ["phi2"]),
        ("phi3", lambda: cenario_viola_phi3(circuito), ["phi3"]),
        ("janela_P20", lambda: cenario_viola_janela_p20(circuito), ["janela_P20"]),
        ("janela_P90", lambda: cenario_viola_janela_p90(circuito), ["janela_P90"]),
        ("perda_P30", lambda: cenario_viola_perda_p30(circuito), ["perda_P30"]),
        ("perda_P60", lambda: cenario_viola_perda_p60(circuito), ["perda_P60"]),
        ("perda_limite", lambda: cenario_perda_no_limite(circuito), []),
        ("phi4", lambda: cenario_viola_phi4(circuito), ["phi4"]),
        ("estrutural", lambda: cenario_viola_estrutural(circuito), ["phi4", "phi5", "phi6"]),
    ]


CIRCUITOS = ["frontal", "traseira"]


# ========================================================================= #
# Cenario bonus: fase DESATIVADA aparecendo no trace                        #
# ========================================================================= #
def cenario_fase_desativada_aparece() -> Trace:
    """Injeta P70 (Segundo Vacuo) logo apos P50, mesmo P70 estando
    DESATIVADA nesta receita (P60 NAO serve para este papel: na Recipe A ele esta
    ATIVO). Simula, por exemplo, uma
    reversao indevida de receita ou um erro de rotulagem de fase no PLC.

    Deve violar phi6 (a fase nao pertence a sequencia ativa esperada), mesmo
    que as outras propriedades no resto do trace continuem OK. Os timestamps
    das fases seguintes nao sao deslocados de proposito -- irrelevante aqui,
    pois o que este cenario testa e a SEQUENCIA (phi6), nao a coerencia
    temporal.
    """
    recs = _build_records("frontal")
    p50 = recs[4]  # STANDBY, TRANSIT, P20, P30, P50 -> indice 4
    p70 = PhaseRecord("P70", p50.timestamp_saida, p50.timestamp_saida + 5.0, 0.0)
    novos = recs[:5] + [p70] + recs[5:]
    return Trace(
        novos, "frontal",
        "Fase desativada aparece -- P70 injetado apos P50 (nao faz parte da sequencia ativa)",
    )
