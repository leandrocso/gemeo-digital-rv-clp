"""
monitor.py -- Monitor de runtime verification (camada de ORQUESTRACAO).

Esta e a parte "pythonica" e descartavel do monitor. Ela:
  1. recebe um Trace (dataclasses, strings, None) e um CircuitConfig (os
     parametros da receita corrente para o circuito frontal ou traseira);
  2. traduz o Trace para listas paralelas de numeros (o formato que
     monitor_core.py -- futuramente C -- entende);
  3. chama phi1..phi6, MAIS uma checagem de janela generica para cada fase
     ativa com MIN/MAX que nao seja P50/P80/P100 (ver GENERALIZACAO abaixo);
  4. devolve um resultado RICO por propriedade (nome de fase, timestamp,
     atraso de deteccao, texto legivel) para o relatorio.

Na Fase 2, monitor_core.py vira C e roda no ESBMC; ESTE arquivo continua Python.

--------------------------------------------------------------------------------
GENERALIZACAO: janelas de valor por fase ATIVA
--------------------------------------------------------------------------------
A receita Recipe A define MIN/MAX para P20, P50, P80 e P90. Em vez de uma lista
de "phiN" hardcoded por fase, `cfg.janelas` (ver config.py) e um dict de
tamanho VARIAVEL {fase: (min,max)} com uma entrada por fase ativa que tiver
janela formal na receita. `run_monitor` mantem phi1=P80 e phi3=P50 com esses nomes
(sao as duas fases ja motivadas na Secao III/IV do artigo), e emite um
resultado generico `janela_<FASE>` para qualquer OUTRA fase de `cfg.janelas`
(ex. `janela_P20`, `janela_P90` na Recipe A) -- mesma funcao do nucleo
(check_janela_na_fase), so ID do resultado dinamico.

P30 e P60 tem so TARGET (sem MIN/MAX) na receita, mas o codigo do CLP mostra
que o TARGET e a PERDA MAXIMA tolerada: eles recebem a checagem
`perda_<FASE>` = G(estado = FASE -> perda <= TARGET) (check_perda_maxima,
fronteira fechada). `cfg.perdas` ({fase: limite}) diz quais.

--------------------------------------------------------------------------------
ATRASO DE DETECCAO (campo atraso_deteccao_s)
--------------------------------------------------------------------------------
E o tempo, contado a partir do PRIMEIRO registro do trace (normalmente
STANDBY), no instante em que o monitor consegue AFIRMAR a violacao. Serve
para comparar cenarios entre si; NAO e o mesmo que o "T_ciclo_max" formal de
phi5 (que comeca em P20, nao no primeiro registro -- ver monitor_core.py).

--------------------------------------------------------------------------------
TRANSIT -- METRICA INFORMATIVA, NAO PROPRIEDADE FORMAL
--------------------------------------------------------------------------------
TRANSIT nao vem da receita (e deslocamento mecanico) e fica FORA do escopo de
phi5 (ver check_phi5_duracao_ciclo). `tempo_transit_informativo()` devolve a
duracao de TRANSIT so para constar no relatorio/log -- ela nao gera nenhum
veredito de satisfeita/violada.
"""

from __future__ import annotations

from dataclasses import dataclass

import guarda
import monitor_core as core
from automaton import NUM_PHASES, Phase, phase_name


@dataclass
class PropertyResult:
    """Resultado de UMA propriedade sobre UM trace."""

    prop_id: str                    # "phi1".."phi6" ou "janela_<FASE>"
    descricao: str                  # formalizacao resumida
    satisfeita: bool                # True = OK, False = violada
    aplicavel: bool                 # False => nao pode ser avaliada (ex. fase ausente)
    fase_violacao: str              # nome da fase onde violou, ou "-"
    timestamp_violacao: float | None  # instante absoluto da deteccao (s)
    atraso_deteccao_s: float | None   # deteccao medida a partir do 1o registro do trace (s)
    valor_observado: float          # valor medido relevante
    limite: float                   # limiar esperado
    unidade: str                    # unidade de valor_observado/limite
    detalhe: str = ""               # frase legivel para o relatorio


def _flatten(trace):
    """Trace (dataclasses) -> listas paralelas de numeros (formato do nucleo/C).

    Retorna: n, states, t_in, t_out, valor
    """
    n = len(trace.records)
    states = [0] * n
    t_in = [0.0] * n
    t_out = [0.0] * n
    valor = [0.0] * n
    for i, r in enumerate(trace.records):
        # Nome da fase ("P50") -> indice inteiro (4). O nucleo so lida com int.
        states[i] = int(Phase[r.estado])
        t_in[i] = float(r.timestamp_entrada)
        t_out[i] = (
            core.TIMESTAMP_INEXISTENTE
            if r.timestamp_saida is None
            else float(r.timestamp_saida)
        )
        valor[i] = float(r.valor_mbar)
    return n, states, t_in, t_out, valor


def tempo_transit_informativo(trace) -> float | None:
    """Duracao de TRANSIT (s), so para log/relatorio -- NAO e uma propriedade
    formal (ver docstring do modulo). None se TRANSIT nao ocorre no trace."""
    r = trace.busca_fase("TRANSIT")
    return r.duracao_s if r is not None else None


def _resultado_janela(prop_id, descricao_fmt, nome_fase, unidade, v, idx, obs, lim, t_in, cycle_start):
    """Monta um PropertyResult a partir do retorno de check_janela_na_fase.
    Compartilhado por phi1, phi3 e pelas janelas genericas (janela_P20,
    janela_P90, ...). (phi2 nao usa mais isto -- ver o bloco phi2 abaixo.)"""
    aplicavel = idx >= 0
    det = t_in[idx] if (idx >= 0 and v == 1) else None
    if not aplicavel:
        fase, detalhe = "-", f"{nome_fase} ausente no trace -- implicacao vacuamente verdadeira"
    elif v == 1:
        fase = nome_fase
        detalhe = f"valor {obs:.2f} {unidade} em {nome_fase} (limite cruzado: {lim:.2f} {unidade})"
    else:
        fase = "-"
        detalhe = f"valor {obs:.2f} {unidade} em {nome_fase} (dentro da janela, limite mais proximo {lim:.2f})"
    return PropertyResult(
        prop_id, descricao_fmt, v == 0, aplicavel, fase, det,
        (det - cycle_start) if det is not None else None,
        obs, lim, unidade, detalhe,
    )


def run_monitor(trace, cfg) -> list[PropertyResult]:
    """Roda phi1..phi6 sobre `trace`, usando os parametros de `cfg`
    (config.CircuitConfig do circuito correspondente ao trace), mais uma
    checagem de janela generica por fase ativa com MIN/MAX alem de P50/P80.

    Retorna a lista de PropertyResult na ordem phi1, phi2, phi3,
    janela_<outras fases>, perda_<P30/P60>, phi4, phi5, phi6.
    """
    n, states, t_in, t_out, valor = _flatten(trace)
    cycle_start = t_in[0] if n > 0 else 0.0
    out: list[PropertyResult] = []

    # ----------------------------- phi1 (P80 - Carga) ----------------------------- #
    minimo, maximo = cfg.janelas["P80"]
    v, idx, obs, lim = guarda.check_janela_guardada(n, states, valor, int(Phase.P80), minimo, maximo)
    out.append(_resultado_janela(
        "phi1", f"G(P80 -> {minimo:.2f} <= valor < {maximo:.2f} mbar)",
        "P80", "mbar", v, idx, obs, lim, t_in, cycle_start,
    ))

    # ----------------------------- phi2 (Nivelamento -- REDESENHADA) ------------- #
    # G(ciclo -> ID_FALHA != codigo_falha_nivelamento). NAO e mais uma janela de
    # valor: validamos contra o banco real (dump_sintetico.sql) e o campo P100_PV nunca
    # e gravado pelo equipamento -- limitacao real de observabilidade, nao
    # simplificacao nossa. Ver monitor_core.check_falha_nao_reportada e o
    # README ("phi2 -- de janela de valor a verificacao estrutural").
    v, idx, obs, lim = core.check_falha_nao_reportada(
        int(trace.id_falha_relatada), int(cfg.codigo_falha_nivelamento)
    )
    # Nao ha uma fase especifica do trace associada (e um fato sobre o ciclo
    # inteiro, relatado pelo equipamento) -- usamos o instante do ultimo
    # registro como "quando a informacao fica disponivel".
    if n > 0:
        t_fim = t_out[n - 1] if t_out[n - 1] != core.TIMESTAMP_INEXISTENTE else t_in[n - 1]
    else:
        t_fim = None
    det = t_fim if v == 1 else None
    fase = "ciclo" if v == 1 else "-"
    if v == 1:
        detalhe = f"equipamento reportou ID_FALHA={int(obs)} (falha de nivelamento; proibido={int(lim)})"
    else:
        detalhe = f"equipamento nao reportou falha de nivelamento (ID_FALHA={int(obs)}, proibido={int(lim)})"
    out.append(
        PropertyResult(
            "phi2", "G(ciclo -> ID_FALHA != codigo_falha_nivelamento)",
            v == 0, True, fase, det,
            (det - cycle_start) if det is not None else None,
            obs, lim, "cod", detalhe,
        )
    )

    # ----------------------------- phi3 (P50 - Primeiro Vacuo) -------------------- #
    minimo, maximo = cfg.janelas["P50"]
    v, idx, obs, lim = guarda.check_janela_guardada(n, states, valor, int(Phase.P50), minimo, maximo)
    out.append(_resultado_janela(
        "phi3", f"G(P50 -> {minimo:.2f} <= valor < {maximo:.2f} mbar)  [c/ vazamento embutido]",
        "P50", "mbar", v, idx, obs, lim, t_in, cycle_start,
    ))

    # ------------------- janelas genericas (outras fases ativas com MIN/MAX) ----- #
    # GENERALIZACAO: qualquer fase de cfg.janelas alem de P80/P50 (ex. P20, P90
    # na Recipe A) recebe a MESMA checagem, com ID dinamico "janela_<FASE>". Ver
    # docstring do modulo.
    for fase_code in sorted(cfg.janelas):
        if fase_code in ("P80", "P50"):
            continue
        minimo, maximo = cfg.janelas[fase_code]
        v, idx, obs, lim = guarda.check_janela_guardada(
            n, states, valor, int(Phase[fase_code]), minimo, maximo
        )
        out.append(_resultado_janela(
            f"janela_{fase_code}", f"G({fase_code} -> {minimo:.2f} <= valor < {maximo:.2f} mbar)",
            fase_code, "mbar", v, idx, obs, lim, t_in, cycle_start,
        ))

    # ------------------- perdas maximas (P30 teste de pressao, P60 teste de vacuo) -- #
    # TARGET da receita = perda maxima tolerada (codigo do CLP). Ver
    # monitor_core.check_perda_maxima.
    for fase_code in sorted(cfg.perdas):
        limite_perda = cfg.perdas[fase_code]
        v, idx, obs, lim = guarda.check_perda_guardada(
            n, states, valor, int(Phase[fase_code]), limite_perda
        )
        out.append(_resultado_janela(
            f"perda_{fase_code}", f"G({fase_code} -> perda <= {limite_perda:.2f} mbar)",
            fase_code, "mbar", v, idx, obs, lim, t_in, cycle_start,
        ))

    # ----------------------------- phi4 (timing por fase) ------------------------- #
    # phi4 como G(guarda -> prazo) (guarda.py): STANDBY/TRANSIT tem prazo "sem limite" -> guarda desligada. Lote: sem atraso de publicacao.
    v, idx, obs, lim = guarda.check_phi8_guardado(n, states, t_in, t_out, cfg.t_max_por_fase, NUM_PHASES, 0.0)
    if idx >= 0:
        det = t_in[idx] + lim  # instante do deadline: entrada da fase + T_i_max
        fase = phase_name(states[idx])
        if obs == core.TIMESTAMP_INEXISTENTE:
            detalhe = f"{fase} entrou em t={t_in[idx]:.2f} s e nunca registrou saida (ciclo travou)"
        else:
            detalhe = f"{fase} durou {obs:.3f} s (limite {lim:.3f} s)"
    else:
        det = None
        fase = "-"
        detalhe = "todas as fases sairam dentro do tempo maximo"
    out.append(
        PropertyResult(
            "phi4", "G(entrar(fase) -> F<=T_i_max(sair(fase)))",
            v == 0, True,
            fase, det,
            (det - cycle_start) if det is not None else None,
            obs, lim, "s", detalhe,
        )
    )

    # ----------------------------- phi5 (timing do trecho automatizado) ---------- #
    v, idx, obs, lim = guarda.check_phi9_guardado(
        n, states, t_in, t_out, int(Phase.P20), int(Phase.PROCESS_END), float(cfg.t_ciclo_max)
    )
    # Localiza a entrada em P20 so para reportar o instante absoluto do deadline
    # (a propria checagem no nucleo ja faz essa busca internamente).
    i_p20 = 0
    while i_p20 < n and states[i_p20] != int(Phase.P20):
        i_p20 = i_p20 + 1
    t_p20 = t_in[i_p20] if i_p20 < n else None

    aplicavel5 = not (v == 0 and idx == -1)  # (v=0, idx=-1) so ocorre quando P20 nunca aparece
    if not aplicavel5:
        det, fase = None, "-"
        detalhe = "P20 ausente no trace -- phi5 nao avaliavel"
    elif v == 1:
        det = (t_p20 + lim) if t_p20 is not None else None
        if idx < 0:
            fase = "PROCESS_END nao atingido"
            detalhe = (
                f"PROCESS_END nunca ocorreu apos P20; decorridos {obs:.1f} s "
                f"(limite {lim:.1f} s)"
            )
        else:
            fase = "PROCESS_END"
            detalhe = f"P20->PROCESS_END levou {obs:.1f} s (limite {lim:.1f} s)"
    else:
        det, fase = None, "-"
        detalhe = f"P20->PROCESS_END completou em {obs:.1f} s (limite {lim:.1f} s)"
    out.append(
        PropertyResult(
            "phi5", "G(entrar(P20) -> F<=T_ciclo_max(entrar(PROCESS_END)))",
            v == 0, aplicavel5, fase, det,
            (det - cycle_start) if det is not None else None,
            obs, lim, "s", detalhe,
        )
    )

    # ----------------------------- phi6 (conformidade da sequencia ativa) -------- #
    # GENERALIZADO: usa cfg.active_sequence (lida do JSON da receita corrente,
    # ja derivada dos flags ATIVO -- ver config.py), NAO mais uma lista fixa.
    active_idx = [int(p) for p in cfg.active_sequence]
    nomes_ativos = {p.name for p in cfg.active_sequence}
    v, idx, obs, lim = core.check_phi6_sequencia_ativa(n, states, active_idx, len(active_idx))
    if v == 0:
        fase, det, detalhe = "-", None, "trace percorreu a sequencia ativa da receita, em ordem"
    elif idx == -2:  # trace curto
        last = n - 1
        fase = phase_name(states[last]) if n > 0 else "-"
        det = (
            t_out[last]
            if (n > 0 and t_out[last] != core.TIMESTAMP_INEXISTENTE)
            else (t_in[last] if n > 0 else None)
        )
        detalhe = (
            f"trace tem {int(obs)}/{int(lim)} fases da sequencia ativa -- "
            f"ciclo nao completou (parou em {fase})"
        )
    elif idx == -3:  # trace longo
        fase = "-"
        det = t_in[n - 1] if n > 0 else None
        detalhe = f"trace tem {int(obs)} fases, mais que as {int(lim)} da sequencia ativa"
    else:  # ordem divergiu na posicao idx
        fase = phase_name(states[idx])
        det = t_in[idx]
        vista, esperada = int(obs), int(lim)
        if fase not in nomes_ativos:
            detalhe = (
                f"posicao {idx}: fase DESATIVADA nesta receita ({fase}) apareceu no trace "
                f"-- esperada {phase_name(esperada)}"
            )
        else:
            detalhe = f"posicao {idx}: fase vista {phase_name(vista)}, esperada {phase_name(esperada)}"
    out.append(
        PropertyResult(
            "phi6", f"Trace percorre a sequencia ativa ({len(active_idx)} fases, em ordem, sem travar)",
            v == 0, True,
            fase, det,
            (det - cycle_start) if det is not None else None,
            obs, lim, "idx", detalhe,
        )
    )

    return out
