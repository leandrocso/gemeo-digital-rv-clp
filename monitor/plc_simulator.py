"""
plc_simulator.py -- SIMULADOR do fluxo de eventos que o CLP publica ao PC.

Nao ha comunicacao direta com o CLP neste projeto, entao o monitor online
(online_monitor.py) e exercitado contra esta fonte simulada. O simulador segue
a maquina de estados do programa do fabricante (plc_model.py) e a regra de
publicacao do DB62:

  - cada troca de passo e publicada com ATRASO de ATRASO_PUBLICACAO_S (1 s,
    `TMR_DV_PASSO_DELAY`), e um passo que dura MENOS que isso nunca e publicado
    (passos desativados na receita, P42/P72 sem espera real...);
  - o valor do passo (`A*_RESULT_PASSO_nnn`) e publicado ao fim do passo;
  - ao falhar qualquer passo (limite violado, tempo excedido ou parada do
    operador `BPC1`) o CLP desvia para P40 -> P110 -> P120 -> P15 -> P10.

AVISO: o simulador reproduz o que LEMOS no codigo do CLP; ele NAO e a maquina.
Serve para (a) testar que o monitor aceita todos os caminhos legitimos e rejeita
os ilegitimos, e (b) medir o atraso de deteccao dos prazos. Nao valida o
comportamento real do equipamento.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

import plc_model as plc
from online_monitor import Evento


@dataclass
class CenarioSim:
    nome: str
    descricao: str
    eventos: list
    t_fim: float                         # instante ate o qual o fluxo (e os ticks) vai
    esperado: set = field(default_factory=set)   # propriedades que DEVEM ser violadas
    t_ocorrencia: float | None = None    # instante "real" da anomalia injetada (p/ medir latencia)
    classe_esperada: str | None = None   # classe final do ciclo
    termina_ciclo: bool = True


# codigo de falha por (passo, lado) -- convencao do CLP (dezena = passo)
def _codigo(passo: int, lado: str) -> int:
    if passo == 30:
        return 30            # perda de pressao acima do limite (LowLimit de TESTE_PRESSAO)
    if passo == 60:
        return 61            # perda de vacuo acima do limite (HighLimit)
    if lado == "min":
        return passo
    if lado == "max":
        return passo + 1
    return passo + 2         # interrupcao do operador


def _dur_nominal(passo: int, par: dict | None, rng: random.Random) -> float:
    if passo == 10:
        return 3.0
    if passo == 15:
        return 4.0
    if passo in (42, 72):
        return rng.choice((0.0, 1.8)) if passo == 42 else rng.choice((0.0, 2.5))
    t = plc.tempo_esperado_s(passo, par)
    if t is None:
        return 1.0
    if passo == 72:
        return 0.0
    jitter = 1.0 + rng.uniform(-0.03, 0.03)
    if passo == 80:
        jitter *= 0.92       # a carga termina quando o volume e atingido (antes do timeout)
    return t * jitter


def _caminho_nominal(par: dict | None) -> list:
    ativos = plc.passos_ativos(par)
    out = [10, 15, 20, 30, 40, 42, 50, 60, 70, 72, 80, 85, 90, 100, 110, 120, 130, 135]
    return [p for p in out if (p not in plc.PASSOS_DE_RECEITA) or p in ativos]


def _valor_nominal(passo: int, par: dict | None) -> float | None:
    info = (par or {}).get(f"P{passo}")
    if not info or not info.get("ativo"):
        return None
    if passo in (30, 60):
        return 0.10                                   # perda pequena, abaixo do TARGET
    if "min" in info and "max" in info:
        return float(info.get("target", (info["min"] + info["max"]) / 2.0))
    return None


def _publica(segs, t0, lag=plc.ATRASO_PUBLICACAO_S):
    """segs = [(passo, dur_real|None, pv|None)] -> (eventos_passo_e_resultado, t_fim_real).
    dur None = passo que nunca termina (o fluxo acaba ali)."""
    ev = []
    t = t0
    for passo, dur, pv in segs:
        if dur is None:
            ev.append(Evento(t + lag, "passo", passo))
            return ev, None
        if dur >= lag:
            ev.append(Evento(t + lag, "passo", passo))
            if pv is not None:
                ev.append(Evento(t + dur + lag - 0.05, "resultado", pv, passo))
        t += dur
    return ev, t


def gera(circuito: str, parametros: dict | None, nome: str, seed: int = 7, **kw) -> CenarioSim:
    rng = random.Random(seed)
    lag = plc.ATRASO_PUBLICACAO_S
    t0 = 0.0
    base = _caminho_nominal(parametros)

    def seg_nominais(ate_passo=None, frac_ultimo=1.0, pv_override=None, dur_override=None):
        segs = []
        for p in base:
            d = (dur_override or {}).get(p, _dur_nominal(p, parametros, rng))
            pv = _valor_nominal(p, parametros)
            if pv_override and p in pv_override:
                pv = pv_override[p]
            if ate_passo is not None and p == ate_passo:
                segs.append((p, d * frac_ultimo, pv))
                return segs
            segs.append((p, d, pv))
        return segs

    def cauda_aborto(passo_falha):
        """Depois da falha, segundo o grafo do CLP: falha em P20/P30/P50/P60/P70/P100
        -> P40 (5 s) -> P110; falha em P80/P85/P90 -> P100 (nivelamento) -> P110.
        Em seguida P120 (reprovado) -> P15 -> P10."""
        if passo_falha in (80, 85, 90):
            ini = [(100, plc.tempo_esperado_s(100, parametros) or 3.0, None)]
        else:
            ini = [(40, 5.0, None)]
        return ini + [(110, 2.0, None), (120, 5.0, None), (15, 4.0, None), (10, 3.0, None)]

    desc = nome
    esperado: set = set()
    t_oc = None
    classe = None
    eventos: list = []
    t_fim = 0.0

    if nome == "nominal":
        segs = seg_nominais()
        segs.append((10, 3.0, None))
        ev, t_end = _publica(segs, t0)
        i110 = next(i for i, e in enumerate(ev) if e.tipo == "passo" and e.valor == 110)
        ev.insert(i110, Evento(ev[i110].t, "status", 3))
        ev.insert(0, Evento(t0 + 0.1, "falha", 0))
        eventos, t_fim, classe = ev, t_end + 1.0, "aprovado"
        desc = "ciclo nominal (aprovado), com P42/P72/P70/P85 nao observados"

    elif nome in ("falha_limite", "aborto_operador", "timeout_p80"):
        passo = kw.get("passo", 80)
        lado = {"falha_limite": kw.get("lado", "max"), "aborto_operador": "op", "timeout_p80": "tempo"}[nome]
        if nome == "timeout_p80":
            passo, codigo = 80, plc.CODIGO_TEMPO_EXCEDIDO_CARGA
        else:
            codigo = _codigo(passo, lado)
        pv_over = None
        frac = 1.0
        if nome == "falha_limite":
            info = parametros[f"P{passo}"]
            if passo in (30, 60):
                pv_over = {passo: info["target"] + 0.5}
            elif lado == "max":
                pv_over = {passo: info["max"] + 1.0}
            else:
                pv_over = {passo: info["min"] - 1.0}
        if nome == "aborto_operador":
            frac = kw.get("frac", 0.5)
        dur_over = {80: plc.tempo_esperado_s(80, parametros)} if nome == "timeout_p80" else None
        segs = seg_nominais(ate_passo=passo, frac_ultimo=frac, pv_override=pv_over, dur_override=dur_over)
        t_falha = sum(d for _, d, _ in segs)
        segs = segs + cauda_aborto(passo)
        ev, t_end = _publica(segs, t0)
        ev.append(Evento(t_falha + lag - 0.1, "falha", codigo))
        i110 = next(i for i, e in enumerate(ev) if e.tipo == "passo" and e.valor == 110)
        ev.insert(i110, Evento(ev[i110].t, "status", 2))
        ev.sort(key=lambda e: e.t)
        eventos, t_fim = ev, t_end + 1.0
        if nome == "falha_limite":
            prop = {20: "janela_P20", 50: "phi3", 80: "phi1", 90: "janela_P90", 30: "perda_P30", 60: "perda_P60"}[passo]
            esperado, t_oc = {prop}, t_falha + lag
            classe = "reprovado_processo"
            desc = f"falha de processo em P{passo} ({lado}), codigo {codigo}"
        elif nome == "timeout_p80":
            classe = "reprovado_processo"
            desc = "P80 estoura o timeout da carga (codigo 83) -- caminho legitimo, nada viola"
        else:
            classe = "interrompido_operador"
            desc = f"operador aperta PARAR em P{passo} (codigo {codigo}) -- caminho legitimo"

    elif nome in ("travado", "lento"):
        passo = kw["passo"]
        segs = seg_nominais(ate_passo=passo)
        segs = segs[:-1]
        t_ini = sum(d for _, d, _ in segs)
        limite = plc.vetor_t_max(parametros)[plc.IDX[passo]]
        if nome == "travado":
            segs.append((passo, None, None))
            ev, _ = _publica(segs, t0)
            t_fim = t_ini + lag + limite + 10.0
            eventos = ev
            t_oc = t_ini + lag + limite
            desc = f"P{passo} entra e NUNCA sai (ciclo travado)"
            termina = False
        else:
            lento = limite * 1.5
            resto = [(p, d, pv) for (p, d, pv) in seg_nominais() if p in base[base.index(passo) + 1:]]
            segs.append((passo, lento, _valor_nominal(passo, parametros)))
            segs += resto + [(10, 3.0, None)]
            ev, t_end = _publica(segs, t0)
            eventos, t_fim = ev, t_end + 1.0
            t_oc = t_ini + lag + limite
            desc = f"P{passo} dura {lento:.0f} s (limite {limite:.1f} s) mas termina"
        esperado = {"phi4"}
        classe = None
        return CenarioSim(nome, desc, sorted(eventos, key=lambda e: e.t), t_fim, esperado, t_oc, classe,
                          termina_ciclo=False)

    elif nome == "transicao_ilegal":
        # `trajeto` e a lista de passos (a partir de 10) com duracao nominal
        seq = kw["trajeto"]
        segs = [(p, _dur_nominal(p, parametros, rng), _valor_nominal(p, parametros)) for p in seq]
        # garante que os passos observaveis tenham >= 1 s (para o PC os ver)
        segs = [(p, max(d, 2.0), pv) for p, d, pv in segs]
        ev, t_end = _publica(segs, t0)
        eventos, t_fim = ev, t_end + 1.0
        esperado, t_oc = {"phi6"}, None
        desc = kw.get("desc", f"trajeto ilegal {seq}")
        return CenarioSim(nome, desc, sorted(eventos, key=lambda e: e.t), t_fim, esperado, t_oc, None,
                          termina_ciclo=False)

    else:
        raise ValueError(nome)

    return CenarioSim(nome, desc, sorted(eventos, key=lambda e: e.t), t_fim, esperado, t_oc, classe)
