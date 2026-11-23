"""
online_monitor.py -- Monitor ONLINE de phi4 e phi6 sobre um FLUXO DE EVENTOS de
passo do CLP.

Por que existe: o banco so tem o resultado do ciclo, entao phi4 (duracao por
fase) e phi6 (sequencia) nunca foram avaliadas contra o equipamento. Este
monitor consome o que o CLP PUBLICA ao PC (DB62 `DV_PLC_PC`: passo, status,
falha, valor de cada passo) como uma sequencia de eventos com horario. De ONDE
vem esse fluxo e problema de um adaptador (nao ha comunicacao direta com o CLP
neste projeto -- ver plc_simulator.py para a fonte simulada usada nos testes).

--------------------------------------------------------------------------------
COMO E MONITORADO (sempre pelas MESMAS funcoes verificadas de monitor_core)
--------------------------------------------------------------------------------
Monitoramento por REAVALIACAO do trace parcial: a cada evento (e a cada `tick`)
o trace do ciclo em andamento e passado ao nucleo -- nao ha logica de
propriedade nova aqui, entao as provas ESBMC do nucleo continuam valendo.

  - phi4 ONLINE: o prazo de um passo e detectado QUANDO ESTOURA, sem esperar o
    passo terminar. O passo aberto entra no nucleo com t_out = agora; se
    (agora - entrada) > T_max, `check_phi4_duracao_fases` viola. T_max =
    tempo esperado x 1,20 + 1 s de atraso de publicacao (plc_model).
  - phi6 ONLINE (relacao de transicao): cada novo passo e confrontado com o
    grafo do CLP (`check_transicoes_validas`), que aceita o fluxo nominal E o
    aborto (P40 -> P100/P110) e rejeita o que o CLP nao faz.
  - phi5 ONLINE: prazo do trecho P20 -> P110 (valor passado pelo chamador).
  - Valores: ao SAIR de cada passo de receita, o ultimo valor publicado
    (`A*_RESULT_PASSO_nnn`) passa por `check_janela_na_fase` (P20/P50/P80/P90)
    ou `check_perda_maxima` (P30/P60) -- as mesmas regras da validacao em lote.

Alem das violacoes, o monitor CLASSIFICA o ciclo ao termina-lo: aprovado,
reprovado por violacao de processo, ou INTERROMPIDO pelo operador (codigo "final
2"). A parada do operador nao e violacao de propriedade (o caminho e legitimo) --
mas agora e OBSERVADA em tempo real, o que o banco nao permitia.

LIMITES (honestos): a publicacao do passo ao PC atrasa ate ~1 s e passos mais
curtos que isso podem nao aparecer; o grafo cobre os circuitos frontal (A0) e
traseira (A1); o monitor so foi exercitado contra o SIMULADOR do CLP -- nao
contra a maquina.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import guarda
import monitor_core as core
import plc_model as plc

_RAIZ = os.path.dirname(os.path.abspath(__file__))

# Nome da propriedade -> passo, para as checagens de valor (mesmos nomes do
# monitor sintetico e da validacao em lote).
_PROP_JANELA = {20: "janela_P20", 50: "phi3", 80: "phi1", 90: "janela_P90"}
_PROP_PERDA = {30: "perda_P30", 60: "perda_P60"}


@dataclass
class Evento:
    """Um evento do fluxo do CLP (um item publicado em DB62)."""
    t: float
    tipo: str                # "passo" | "status" | "falha" | "resultado"
    valor: float             # passo / status (0..3) / codigo de falha / valor medido
    passo: int | None = None  # so para tipo == "resultado": de qual passo e o valor


@dataclass
class Violacao:
    prop: str                # phi4 | phi5 | phi6 | phi1 | phi3 | janela_* | perda_*
    t_deteccao: float        # instante em que o monitor afirmou a violacao
    passo: int | None        # passo do CLP onde ocorreu
    detalhe: str
    t_ocorrencia: float | None = None   # instante em que a violacao se tornou verdadeira (prazo estourado etc.)

    @property
    def atraso_s(self):
        return None if self.t_ocorrencia is None else self.t_deteccao - self.t_ocorrencia


@dataclass
class ResumoCiclo:
    t_inicio: float
    t_fim: float
    passos: list
    duracoes: list
    desvio: bool                 # percorreu alguma aresta de desvio (falha/aborto)
    status: int | None
    falha: int
    classe: str                  # "aprovado" | "reprovado_processo" | "interrompido_operador" | "inconsistente"
    violacoes: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


def parametros_da_config(circuito: str, caminho: str | None = None) -> dict:
    """Monta o dict de parametros de receita (mesmo formato de
    receita_sql.carregar_limiares: fase -> campo -> valor) a partir de
    config_receita13.json -- para rodar o monitor online sem o dump SQL."""
    caminho = caminho or os.path.join(_RAIZ, "config_receita13.json")
    with open(caminho, "r", encoding="utf-8") as f:
        raw = json.load(f)[circuito]
    ativas = set(raw["sequencia_ativa"])
    par = {}
    for fase in ("P20", "P30", "P50", "P60", "P70", "P80", "P85", "P90", "P100"):
        info = {"ativo": 1 if fase in ativas else 0}
        if fase in raw["t_nominal_receita_s"]:
            info["tempo"] = raw["t_nominal_receita_s"][fase] * (1000.0 if fase == "P100" else 1.0)
        if fase in raw["janelas_mbar"]:
            j = raw["janelas_mbar"][fase]
            info["min"], info["max"] = j["min"], j["max"]
        if fase in raw.get("perdas_maximas_mbar", {}):
            info["target"] = raw["perdas_maximas_mbar"][fase]
        par[fase] = info
    return par


def classe_da_falha(codigo: int) -> str:
    """Classe de um codigo de falha do CLP (convencao da dezena/unidade)."""
    if codigo == 0:
        return "sem_falha"
    if codigo in plc.CODIGOS_INTERRUPCAO_OPERADOR:
        return "interrupcao_operador"
    if codigo == plc.CODIGO_TEMPO_EXCEDIDO_CARGA:
        return "tempo_excedido"
    return {0: "minimo", 1: "maximo"}.get(codigo % 10, "outra")


class MonitorOnline:
    """Monitor de UM circuito. Alimente com `evento()`; chame `tick(agora)`
    periodicamente (ou a cada evento) para detectar prazos que estouram SEM novo
    evento (passo travado)."""

    def __init__(self, circuito: str, parametros: dict | None = None,
                 t_ciclo_max: float | None = None, exigir_inicio: bool = True):
        self.circuito = circuito
        self.parametros = parametros
        self.t_max = plc.vetor_t_max(parametros)
        self.edge_from, self.edge_to = plc.arestas_para_nucleo(circuito, parametros)
        self.t_ciclo_max = t_ciclo_max
        self.nominais = plc.arestas_nominais_observaveis(circuito, parametros)
        self.inicial = plc.IDX[10] if exigir_inicio else -1
        self.janelas = {}
        self.perdas = {}
        if parametros:
            for passo, prop in _PROP_JANELA.items():
                info = parametros.get(f"P{passo}", {})
                if info.get("ativo") and "min" in info and "max" in info:
                    self.janelas[passo] = (info["min"], info["max"])
            for passo in _PROP_PERDA:
                info = parametros.get(f"P{passo}", {})
                if info.get("ativo") and "target" in info and "min" not in info:
                    self.perdas[passo] = info["target"]
        self.ciclos: list[ResumoCiclo] = []
        self.eventos_info: list[str] = []
        self._zera_ciclo()

    # ------------------------------------------------------------------ #
    def _zera_ciclo(self):
        self.passos: list = []     # indices densos
        self.t_in: list = []
        self.t_out: list = []      # None enquanto o passo esta aberto
        self.pv: dict = {}
        self.status = None
        self.falha = 0
        self.violacoes: list[Violacao] = []
        self._vistas: set = set()
        self._avisos: list = []
        self._t_inicio = None

    def _registra(self, prop, chave, t_det, passo, detalhe, t_oc=None):
        if (prop, chave) in self._vistas:
            return None
        self._vistas.add((prop, chave))
        v = Violacao(prop, t_det, passo, detalhe, t_oc)
        self.violacoes.append(v)
        return v

    # ------------------------------------------------------------------ #
    def evento(self, ev: Evento) -> list[Violacao]:
        """Processa um evento; devolve as violacoes NOVAS detectadas."""
        novas: list[Violacao] = []
        if ev.tipo == "resultado":
            if ev.passo is not None:
                self.pv[int(ev.passo)] = float(ev.valor)
        elif ev.tipo == "status":
            self.status = int(ev.valor)
        elif ev.tipo == "falha":
            novo = int(ev.valor)
            if novo != 0 and novo != self.falha:
                self._avisos.append(f"t={ev.t:.1f}s falha {novo} ({classe_da_falha(novo)})")
            self.falha = novo
        elif ev.tipo == "passo":
            novas += self._novo_passo(ev.t, int(ev.valor))
        novas += self.tick(ev.t)
        return novas

    def _novo_passo(self, t: float, passo: int) -> list[Violacao]:
        novas: list[Violacao] = []
        if passo not in plc.IDX:
            v = self._registra("phi6", ("desconhecido", passo), t, None,
                               f"passo {passo} nao existe no programa do CLP", t)
            return [v] if v else []
        # ciclo anterior terminou? (volta ao repouso a partir de um passo final)
        if passo == 10 and self.passos and plc.PASSOS[self.passos[-1]] in (0, 15, 135):
            if self.t_out and self.t_out[-1] is None:
                self.t_out[-1] = t
                novas += self._checagens_saida(len(self.passos) - 1, t)
            self._finaliza_ciclo(t)
        # fecha o passo aberto
        if self.passos and self.t_out[-1] is None:
            self.t_out[-1] = t
            novas += self._checagens_saida(len(self.passos) - 1, t)
        if self._t_inicio is None:
            self._t_inicio = t
        self.passos.append(plc.IDX[passo])
        self.t_in.append(t)
        self.t_out.append(None)
        # phi6: relacao de transicao
        v, i, obs, lim = core.check_transicoes_validas(
            len(self.passos), self.passos, self.edge_from, self.edge_to,
            len(self.edge_from), self.inicial)
        if v == 1:
            a = plc.PASSOS[int(lim)] if i > 0 else None
            b = plc.PASSOS[int(obs)]
            det = (f"transicao {a} -> {b} nao existe no CLP" if i > 0
                   else f"ciclo comecou em {b}, esperado {plc.PASSOS[int(lim)]}")
            nv = self._registra("phi6", ("pos", i), t, b, det, t)
            if nv:
                novas.append(nv)
        return novas

    def _checagens_saida(self, i: int, t: float) -> list[Violacao]:
        """Ao SAIR do passo i: valor (janela/perda) e phi4 do passo fechado."""
        novas = []
        passo = plc.PASSOS[self.passos[i]]
        pv = self.pv.get(passo)
        if pv is not None:
            if passo in self.janelas:
                mn, mx = self.janelas[passo]
                v, _i, obs, lim = guarda.check_janela_guardada(1, [0], [pv], 0, mn, mx)
                if v == 1:
                    nv = self._registra(_PROP_JANELA[passo], ("val", i), t, passo,
                                        f"P{passo}: valor {obs:.2f} fora da janela [{mn:.2f}, {mx:.2f}) (limite cruzado {lim:.2f})", t)
                    if nv:
                        novas.append(nv)
            if passo in self.perdas:
                v, _i, obs, lim = guarda.check_perda_guardada(1, [0], [pv], 0, self.perdas[passo])
                if v == 1:
                    nv = self._registra(_PROP_PERDA[passo], ("val", i), t, passo,
                                        f"P{passo}: perda {obs:.2f} > {lim:.2f}", t)
                    if nv:
                        novas.append(nv)
        return novas

    def tick(self, agora: float) -> list[Violacao]:
        """Avalia os PRAZOS no instante `agora` (passo aberto vira t_out=agora)."""
        novas: list[Violacao] = []
        n = len(self.passos)
        if n == 0:
            return novas
        t_out = [agora if x is None else x for x in self.t_out]
        # phi4 como G(guarda -> prazo): guarda desligada em passo sem prazo e na janela de publicacao (guarda.py; mesmo resultado)
        v, i, obs, lim = guarda.check_phi8_guardado(
            n, self.passos, self.t_in, t_out, self.t_max, plc.NUM_PASSOS, plc.ATRASO_PUBLICACAO_S)
        if v == 1 and i >= 0:
            passo = plc.PASSOS[self.passos[i]]
            nv = self._registra(
                "phi4", ("pos", i), agora, passo,
                f"P{passo} esta/ficou {obs:.1f} s (limite {lim:.1f} s)",
                self.t_in[i] + lim)
            if nv:
                novas.append(nv)
        # phi5: prazo do trecho P20 -> P110. O fim do ciclo e um P110 DEPOIS da primeira entrada em P20; um P110 anterior (ordem ja ilegal para phi6)
        # nao conta. Sem esse fim, o ciclo esta PENDENTE e so se acusa o prazo quando o tempo decorrido estoura (acusacao irrevogavel e nunca
        # antecipada). Antes (v18), "P110 em qualquer ponto do traco" fazia o nucleo tratar 'nao terminou' como violacao num prefixo como [10, 110, 20].
        if self.t_ciclo_max is not None and plc.IDX[20] in self.passos:
            v5, i5, obs5, lim5 = (0, -1, 0.0, 0.0)
            if plc.IDX[110] in self.passos[self.passos.index(plc.IDX[20]) + 1:]:
                v5, i5, obs5, lim5 = guarda.check_phi9_guardado(
                    n, self.passos, self.t_in, t_out, plc.IDX[20], plc.IDX[110], self.t_ciclo_max)
            else:
                dec = agora - self.t_in[self.passos.index(plc.IDX[20])]
                if dec > self.t_ciclo_max:
                    v5, i5, obs5, lim5 = (1, -1, dec, self.t_ciclo_max)
            if v5 == 1:
                t0 = self.t_in[self.passos.index(plc.IDX[20])]
                nv = self._registra("phi5", ("ciclo",), agora, None,
                                    f"P20 -> P110 levou/leva {obs5:.1f} s (limite {lim5:.1f} s)",
                                    t0 + lim5)
                if nv:
                    novas.append(nv)
        return novas

    # ------------------------------------------------------------------ #
    def _finaliza_ciclo(self, t_fim: float):
        passos = [plc.PASSOS[i] for i in self.passos]
        dur = [round((b if b is not None else t_fim) - a, 3) for a, b in zip(self.t_in, self.t_out)]
        desvio = any((a, b) not in self.nominais for a, b in zip(passos, passos[1:]))
        avisos = list(self._avisos)
        cf = classe_da_falha(self.falha)
        if self.falha == 0:
            classe = "aprovado"
            if desvio:
                classe = "inconsistente"
                avisos.append("percorreu caminho de desvio mas nenhum codigo de falha foi publicado")
        elif cf == "interrupcao_operador":
            classe = "interrompido_operador"
        else:
            classe = "reprovado_processo"
        if self.status == 3 and self.falha != 0:
            classe = "inconsistente"
            avisos.append("status APROVADO com codigo de falha diferente de zero")
        self.ciclos.append(ResumoCiclo(
            self._t_inicio, t_fim, passos, dur, desvio, self.status, self.falha,
            classe, list(self.violacoes), avisos))
        self._zera_ciclo()

    def encerra(self, t_fim: float) -> ResumoCiclo | None:
        """Fecha o ciclo em andamento (fim do fluxo)."""
        if not self.passos:
            return None
        if len(self.passos) <= 1 and self.ciclos:
            # so sobrou o P10 de abertura do proximo ciclo: devolve o ultimo ciclo completo
            return self.ciclos[-1]
        self._finaliza_ciclo(t_fim)
        return self.ciclos[-1]
