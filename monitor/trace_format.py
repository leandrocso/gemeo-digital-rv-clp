"""
trace_format.py -- Formato do trace de entrada (a execucao observada da planta).

================================================================================
CANAL DE MEDICAO UNICO
================================================================================
Os dados reais da receita Recipe A (banco dump_sintetico.sql) mostram que a maquina usa
um UNICO canal de medicao, em mbar, para todas as fases com janela (P20, P50,
P80, P90) -- cada uma com sua propria janela [MIN, MAX] na receita. Por isso o
PhaseRecord tem um so campo de valor: `valor_mbar`. O significado fisico (vacuo, pressao de carga,
nivelamento) depende de QUAL fase o registro e -- ver automaton.PHASE_LABELS.

Se o CSV real de producao vier com canais fisicamente separados (ex. um
sensor de vacuo e outro de pressao de carga), adaptar aqui na hora do parser
e verificar se algo alem de valor_mbar precisa voltar a existir.

================================================================================
O QUE E UM "TRACE"
================================================================================
Um *trace* e a sequencia de observacoes feitas sobre a maquina real enquanto
ela executa UM ciclo. Cada observacao corresponde a UMA FASE da SEQUENCIA
ATIVA da receita em vigor (ver automaton.build_active_sequence) -- as
fases desativadas pela receita (na Recipe A: P70, P85, P106) NAO devem aparecer; se
aparecerem, e uma divergencia estrutural (phi6), nao um formato de dado novo.

O monitor (monitor.py) recebe um Trace completo e verifica phi1..phi6.

================================================================================
ESTRUTURA DE CADA REGISTRO (PhaseRecord)
================================================================================
  campo              | tipo   | unidade | significado
  -------------------|--------|---------|--------------------------------------
  estado             | str    |   --    | nome da fase; tem de bater com Phase.*
  timestamp_entrada  | float  |   s     | instante em que a fase comecou
  timestamp_saida    | float  |   s     | instante em que a fase terminou;
                     | ou None|         | None => a fase NAO terminou (ciclo travou)
  valor_mbar         | float  |   mbar  | valor medido nessa fase (vacuo, pressao
                     |        |         | de carga ou nivelamento, dependendo da fase)

O CIRCUITO (frontal ou traseira -- qual cabeca de enchimento gerou o trace) e
um atributo do Trace inteiro, nao de cada fase: os limiares MIN/MAX de
phi1/phi3 e das janelas genericas sao diferentes por circuito (ver config_receita13.json).

================================================================================
MODELO SIMPLIFICADO (importante para adaptar o parser do CSV real depois)
================================================================================
Cada fase carrega UMA amostra de valor_mbar -- o valor representativo / pior
caso daquela fase -- e NAO a serie temporal completa. Quando o CSV real de
producao chegar, o parser devera:
  1. agrupar as linhas do CSV por fase (coluna de estado / codigo da fase);
  2. timestamp_entrada = primeiro timestamp da fase; timestamp_saida = ultimo
     (ou None se a fase nunca fecha);
  3. valor_mbar = o valor mais desfavoravel da fase em relacao a janela
     MIN/MAX dela (para P50/P80/P100 sao propriedades G(...), "nunca sair da
     janela" -- o pior caso e o que teria maior chance de violar);
  4. identificar o CIRCUITO (frontal/traseira) a partir da coluna/processo do
     CSV e montar `Trace(records=[...], circuito="frontal"|"traseira")`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PhaseRecord:
    """Uma fase executada pela planta, com seu valor medido (mbar)."""

    estado: str
    timestamp_entrada: float
    timestamp_saida: float | None
    valor_mbar: float

    @property
    def duracao_s(self) -> float | None:
        """Duracao da fase em segundos; None se a fase nao terminou."""
        if self.timestamp_saida is None:
            return None
        return self.timestamp_saida - self.timestamp_entrada


@dataclass
class Trace:
    """Um ciclo (real ou sintetico) de UM circuito da maquina."""

    records: list[PhaseRecord]  # fases executadas, em ordem
    circuito: str                # "frontal" ou "traseira"
    descricao: str = ""          # rotulo do cenario, para o relatorio
    id_falha_relatada: int = 0   # codigo de falha que o EQUIPAMENTO reportou
                                  # para este ciclo (campo ID_FALHA de
                                  # tab_resultados). 0 = nenhuma falha
                                  # relatada (default para traces sinteticos
                                  # que nao mexem nisso). Usado por phi2 --
                                  # ver monitor_core.check_falha_nao_reportada
                                  # e o README ("phi2 -- de janela de valor a
                                  # verificacao estrutural").

    def nomes_das_fases(self) -> list[str]:
        """Lista dos nomes de fase na ordem em que aparecem no trace."""
        return [r.estado for r in self.records]

    def busca_fase(self, nome_estado: str) -> PhaseRecord | None:
        """Primeiro registro com estado == nome_estado, ou None."""
        for r in self.records:
            if r.estado == nome_estado:
                return r
        return None
