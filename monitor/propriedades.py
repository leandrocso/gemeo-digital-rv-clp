# -*- coding: utf-8 -*-
"""
propriedades.py -- CATALOGO FORMAL das condicoes do monitor (Fase 1).

Uma entrada por condicao, com os DOIS nomes (o do codigo e o do artigo), a formula LTLf, a classe segundo a
taxonomia de Morse et al. (SoSyM 2013), a guarda (quando a checagem fica suspensa) e onde ela esta
implementada (C e Python). E a fonte unica da tabela `docs/tabela_propriedades.md`
(`python gerar_tabela_propriedades.py`) e dos nomes dos relatorios (`rotulo()`).

NAO renomeia nada no codigo: `nome_codigo` e o `prop_id` historico (phi1, janela_P20, ...). O mapeamento
tambem esta no README (secao "Equivalencia entre os nomes do codigo e os do artigo"); tests/test_catalogo.py
confere os dois.

CLASSES (definicao usada aqui; a classificacao e proposta dos autores, a validar com o orientador)
  safety              G(psi): o "algo ruim" e UMA observacao (um registro) fora do permitido.
  guarded_safety      G(guarda -> psi): safety cuja obrigacao so existe enquanto a guarda vale; fora dela a condicao
                      e vacuamente verdadeira (a checagem fica suspensa). Aqui, a guarda e "estar no passo p".
  co-safety           "algo bom acaba acontecendo", refutavel so no fim; so ha UM bom prefixo que a confirma.
                      Nenhuma condicao do catalogo e co-safety pura (a parte "o passo termina" de phi8/phi9 seria,
                      sem prazo; e o prazo que a transforma em safety).
  resposta_com_prazo  G(gatilho -> F<=T resposta): em LTLf com prazo, o estouro e um bad prefix => e safety.
  sequencia           o traco tem de ser exatamente uma sequencia dada: safety (nao desviar) + co-safety (terminar).

CONTEXTOS em que cada condicao e avaliada: "lote" (validar_dados_reais.py, dado real), "sintetico"
(monitor.py/main.py) e "online" (online_monitor.py). phi4/phi6 nao sao avaliaveis no lote (o banco nao tem
timestamp por passo).
"""
import sys

CLASSES = ("safety", "guarded_safety", "co-safety", "resposta_com_prazo", "sequencia")
CLASSE_ROTULO = {
    "safety": "safety",
    "guarded_safety": "safety com guarda",
    "co-safety": "co-safety",
    "resposta_com_prazo": "resposta com prazo (safety)",
    "sequencia": "sequência (safety + co-safety)",
}
CONTEXTOS = ("lote", "sintetico", "online")
_TODOS = ("lote", "sintetico", "online")

_GUARDA_PASSO = ("at({p}) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale "
                 "vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente")


def _janela(nome_artigo, nome_codigo, fase, descr_fase):
    return dict(
        nome_artigo=nome_artigo, nome_codigo=nome_codigo,
        descricao=f"{descr_fase} ({fase}): o valor fica dentro da janela da receita.",
        formula_ltlf=f"G( at({fase}) → MIN_{fase} ≤ v < MAX_{fase} )",
        classe="guarded_safety", guarda=_GUARDA_PASSO.format(p=fase),
        bad_prefix=f"um registro em {fase} com v fora de [MIN, MAX)",
        funcao_c="check_janela_na_fase", funcao_py="monitor_core.check_janela_na_fase",
        fonte="MIN e MAX da receita, por circuito; limite superior aberto (v < MAX)",
        avaliada_em=_TODOS)


def _perda(nome_artigo, nome_codigo, fase, descr_fase):
    return dict(
        nome_artigo=nome_artigo, nome_codigo=nome_codigo,
        descricao=f"{descr_fase} ({fase}): a perda não passa do TARGET (perda máxima tolerada).",
        formula_ltlf=f"G( at({fase}) → v ≤ TARGET_{fase} )",
        classe="guarded_safety", guarda=_GUARDA_PASSO.format(p=fase),
        bad_prefix=f"um registro em {fase} com perda v acima de TARGET",
        funcao_c="check_perda_maxima", funcao_py="monitor_core.check_perda_maxima",
        fonte="TARGET = perda máxima (programa do CLP), por circuito; limite fechado (v ≤ TARGET)",
        avaliada_em=_TODOS)


PROPRIEDADES = [
    _janela("φ1", "janela_P20", "P20", "Pressurização"),
    _perda("φ2", "perda_P30", "P30", "Teste de pressão"),
    _janela("φ3", "phi3", "P50", "Primeiro vácuo"),
    _perda("φ4", "perda_P60", "P60", "Teste de vácuo"),
    _janela("φ5", "phi1", "P80", "Carga"),
    _janela("φ6", "janela_P90", "P90", "Teste hidráulico"),
    dict(
        nome_artigo="φ7", nome_codigo="phi2",
        descricao="O ciclo não relatou parada do operador no nivelamento (código 102); é sobre o rótulo, não sobre uma medição.",
        formula_ltlf="G( ciclo → ID_FALHA ≠ c102 )",
        classe="safety", guarda="nenhuma (vale em todo o ciclo)",
        bad_prefix="o registro do ciclo com ID_FALHA = c102",
        funcao_c="check_falha_nao_reportada", funcao_py="monitor_core.check_falha_nao_reportada",
        fonte="c102 = código de parada no nivelamento (30 dianteiro, 70 traseiro; tab_falhas_processo)",
        avaliada_em=("lote", "sintetico")),
    dict(
        nome_artigo="φ8", nome_codigo="phi4",
        descricao="Cada passo termina dentro do prazo (tempo esperado × margem + folga de publicação).",
        formula_ltlf="⋀ p∈Pt  G( ent(p) → F≤(1,2·T_p + Δ) sai(p) )",
        classe="resposta_com_prazo",
        guarda="guarda_ativa(p) = 0 em passo sem prazo no CLP (P0, P10, P15, P42 — STANDBY, TRANSIT e esperas) e na janela de "
               "publicação (tempo no passo < Δ = 1 s): não geram obrigação; o +Δ já está somado ao prazo, então a janela não muda resultado",
        bad_prefix="o passo p aberto com o relógio além de 1,2·T_p + Δ sem sai(p) (ou saída depois do prazo)",
        funcao_c="check_phi4_duracao_fases", funcao_py="monitor_core.check_phi4_duracao_fases",
        fonte="T_p = TEMPO da receita ou temporizador do CLP; margem 20 % e Δ = 1 s (decisões de engenharia)",
        avaliada_em=("sintetico", "online")),
    dict(
        nome_artigo="φ9", nome_codigo="phi5",
        descricao="O trecho automático do ciclo (P20 até o fim) termina dentro do prazo.",
        formula_ltlf="G( ent(P20) → F≤Tc ent(Pfim) )",
        classe="resposta_com_prazo",
        guarda="guarda_phi9 = ent(P20): antes dela não há obrigação (STANDBY e TRANSIT ficam de fora do trecho)",
        bad_prefix="o relógio passa de Tc desde ent(P20) sem ent(Pfim)",
        funcao_c="check_phi5_duracao_ciclo", funcao_py="monitor_core.check_phi5_duracao_ciclo",
        fonte="Tc calibrado no lote (p99 × 1,10 dos ciclos sem falha; TEMPOTESTE como proxy); Pfim = P110 no online",
        avaliada_em=_TODOS),
    dict(
        nome_artigo="φ10", nome_codigo="phi6",
        descricao="Todo par de passos consecutivos é uma aresta do grafo do CLP; o ciclo começa em P10.",
        formula_ltlf="at(P10) ∧ G( ( at(a) ∧ X⊤ ) → X ⋁ b∈E*(a) at(b) )",
        classe="guarded_safety",
        guarda="at(a) ∧ X⊤: o último registro (sem próximo) não gera obrigação; P42/P72 e passos desativados "
               "da receita ficam fechados em E*(a), porque o PC não os observa",
        bad_prefix="um par consecutivo (a, b) com b ∉ E*(a), ou o ciclo não começar em P10",
        funcao_c="check_transicoes_validas", funcao_py="monitor_core.check_transicoes_validas",
        fonte="arestas extraídas do programa do CLP (plc_model.py), por circuito",
        avaliada_em=("online",)),
    dict(
        nome_artigo="φ10S", nome_codigo="phi6",
        descricao="O traço percorre exatamente a sequência ativa da receita (monitor sintético).",
        formula_ltlf="at(s1) ∧ X at(s2) ∧ … ∧ X^(n−1) at(sn) ∧ X^n fim",
        classe="sequencia",
        guarda="nenhuma (a sequência inteira é a obrigação)",
        bad_prefix="o primeiro registro que difere da sequência (o 'fim' ausente é a parte co-safety)",
        funcao_c="check_phi6_sequencia_ativa", funcao_py="monitor_core.check_phi6_sequencia_ativa",
        fonte="sequência derivada do campo ATIVO da receita",
        avaliada_em=("sintetico",)),
]

# --------------------------------------------------------------------------- #
# Proposicoes dependentes (Morse et al., secao de proposicoes dependentes)      #
# --------------------------------------------------------------------------- #
PROPOSICOES_EXCLUSIVAS = (
    dict(grupo="at(p), p entre as 13 fases do monitor lote/sintético (Phase: STANDBY, TRANSIT, P20 … PROCESS_END)",
         variavel="estado do registro: um só inteiro por registro (states[i], índices 0 a 12)",
         garantia="por construção (uma variável, uma igualdade por passo) e por teste: Phase sem sinônimos e índices "
                  "iguais aos #define IDX_* de monitor_core.h",
         teste="tests/test_catalogo.py::test_exclusao_mutua_phase"),
    dict(grupo="at(p), p entre os 22 passos do CLP (online: P0, P10, P15, P20 … P135)",
         variavel="passo do registro: um só inteiro por registro (plc_model.PASSOS → índice denso 0 a 21)",
         garantia="por construção e por teste: PASSOS sem repetição e IDX bijetivo",
         teste="tests/test_catalogo.py::test_exclusao_mutua_passos_clp"),
)
# ent(p) e sai(p) sao eventos DO registro de p: implicam at(p) (dependencia), nao sao exclusivos de at(p).
PROPOSICOES_IMPLICACOES = (("ent(p)", "at(p)"), ("sai(p)", "at(p)"))
PROPOSICOES_NAO_EXCLUSIVAS = (
    ("sai(p)", "ent(q)", "q sucessor de p: a troca de passo é um só instante, então os dois eventos podem coincidir; "
                         "por isso nenhuma restrição de exclusão é imposta entre eles"),
    ("ent(p)", "at(p)", "ent(p) ocorre no início do registro e at(p) vale durante todo ele (ent(p) ⇒ at(p))"),
)


# --------------------------------------------------------------------------- #
# Consulta e rotulos                                                           #
# --------------------------------------------------------------------------- #
def _pode_unicode():
    enc = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        "φ≤".encode(enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def nome_artigo_txt(nome, unicode_ok=None):
    """'φ9' -> 'φ9' (console UTF-8) ou 'phi9' (console cp1252, que nao tem o φ)."""
    if unicode_ok is None:
        unicode_ok = _pode_unicode()
    return nome if unicode_ok else nome.replace("φ", "phi")


def por_nome_codigo(nome_codigo, contexto=None):
    """Entradas com esse nome do codigo; com `contexto`, so as avaliadas nele (se houver alguma)."""
    todas = [e for e in PROPRIEDADES if e["nome_codigo"] == nome_codigo]
    if contexto is not None:
        no_ctx = [e for e in todas if contexto in e["avaliada_em"]]
        if no_ctx:
            return no_ctx
    return todas


def por_nome_artigo(nome_artigo):
    for e in PROPRIEDADES:
        if e["nome_artigo"] == nome_artigo:
            return e
    raise KeyError(nome_artigo)


def rotulo(nome_codigo, contexto=None, unicode_ok=None):
    """'phi1' -> 'phi1 (φ5)'. Nome desconhecido volta como veio (nunca falha). phi6 sem contexto -> 'phi6 (φ10/φ10S)'."""
    es = por_nome_codigo(nome_codigo, contexto)
    if not es:
        return nome_codigo
    arts = "/".join(nome_artigo_txt(e["nome_artigo"], unicode_ok) for e in es)
    return f"{nome_codigo} ({arts})"


def legenda_nomes(contexto="lote", unicode_ok=None):
    """Linhas de texto 'nome do codigo = nome do artigo' das condicoes avaliadas no contexto."""
    linhas = []
    for e in PROPRIEDADES:
        if contexto in e["avaliada_em"]:
            linhas.append(f"  {e['nome_codigo']:<11} = {nome_artigo_txt(e['nome_artigo'], unicode_ok):<5} {e['descricao'].split(':')[0]}")
    return linhas


def valida_catalogo():
    """Lista de problemas internos do catalogo (vazia = ok)."""
    erros = []
    campos = ("nome_artigo", "nome_codigo", "descricao", "formula_ltlf", "classe", "guarda", "bad_prefix",
              "funcao_c", "funcao_py", "fonte", "avaliada_em")
    vistos = set()
    for e in PROPRIEDADES:
        for c in campos:
            if not e.get(c):
                erros.append(f"{e.get('nome_artigo')}: campo vazio '{c}'")
        if e["classe"] not in CLASSES:
            erros.append(f"{e['nome_artigo']}: classe invalida {e['classe']!r}")
        if not set(e["avaliada_em"]) <= set(CONTEXTOS):
            erros.append(f"{e['nome_artigo']}: contexto invalido em {e['avaliada_em']}")
        if e["nome_artigo"] in vistos:
            erros.append(f"nome_artigo repetido: {e['nome_artigo']}")
        vistos.add(e["nome_artigo"])
    for ctx in CONTEXTOS:       # dentro de um contexto, o nome do codigo identifica UMA condicao
        nomes = [e["nome_codigo"] for e in PROPRIEDADES if ctx in e["avaliada_em"]]
        if len(nomes) != len(set(nomes)):
            erros.append(f"nome_codigo ambiguo no contexto {ctx}")
    return erros


if __name__ == "__main__":
    problemas = valida_catalogo()
    for e in PROPRIEDADES:
        print(f"{nome_artigo_txt(e['nome_artigo']):<5} {e['nome_codigo']:<11} {e['classe']}")
    print("catalogo ok" if not problemas else "PROBLEMAS: " + "; ".join(problemas))
