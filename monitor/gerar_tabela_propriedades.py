# -*- coding: utf-8 -*-
"""Gera docs/tabela_propriedades.md a partir do catalogo `propriedades.py` (nao edite o .md a mao).

    python gerar_tabela_propriedades.py            # grava docs/tabela_propriedades.md
    python gerar_tabela_propriedades.py --stdout   # so imprime
    python gerar_tabela_propriedades.py --confere  # sai com erro se o arquivo gravado estiver desatualizado
"""
import os
import sys

import propriedades as P

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "docs", "tabela_propriedades.md")


def _ctx(e):
    return ", ".join(e["avaliada_em"])


def gera():
    L = []
    L.append("# Catálogo de condições do monitor\n")
    L.append("*Gerado por `gerar_tabela_propriedades.py` a partir de `propriedades.py`. Não editar à mão.*\n")

    L.append("## 1. Tabela para o artigo (ID, fórmula LTLf, classe)\n")
    L.append("| ID | Condição LTLf | Classe |")
    L.append("|---|---|---|")
    for e in P.PROPRIEDADES:
        L.append(f"| {e['nome_artigo']} | `{e['formula_ltlf']}` | {P.CLASSE_ROTULO[e['classe']]} |")
    L.append("")
    L.append("Notação: `at(p)` = o passo do registro é p; `ent(p)` e `sai(p)` = entrada e saída do passo p; `v` = valor medido; "
             "`F≤T` = eventualmente em até T segundos; `X` = próximo registro (forma forte). "
             "φ1, φ3, φ5 e φ6 têm a mesma forma e podem ser agrupadas numa só linha, como na Tabela II do artigo.\n")

    L.append("## 2. Por que φ8 e φ9 (prazos) são safety e não liveness\n")
    L.append("Vivacidade pura (\"o passo acaba terminando\") nunca é refutada por um traço finito: sempre resta a chance de o passo "
             "terminar depois; sem prazo, só se confirma no fim, o que seria co-safety. Com prazo, \"acaba\" vira \"em até T segundos\": "
             "se o relógio passa de T e o passo continua aberto, existe um prefixo finito do traço, o *bad prefix*, que nenhuma "
             "continuação conserta, porque o tempo só cresce. Ter bad prefix é a definição de safety. "
             "É a diferença entre \"a prensa tem de abrir\" (nunca se dá como falha) e \"a prensa tem de abrir em 5 s\" "
             "(passou de 5 s fechada, falhou, aconteça o que acontecer depois). "
             "Por isso o monitor online acusa no instante em que o prazo estoura, e a acusação é irrevogável.\n")

    L.append("## 3. Mapa completo: nome no código, funções, guarda e bad prefix\n")
    L.append("| ID | Nome no código | Função em C | Função em Python | Avaliada em | Guarda (checagem suspensa quando…) | Bad prefix |")
    L.append("|---|---|---|---|---|---|---|")
    for e in P.PROPRIEDADES:
        L.append(f"| {e['nome_artigo']} | `{e['nome_codigo']}` | `{e['funcao_c']}` | `{e['funcao_py']}` | {_ctx(e)} | "
                 f"{e['guarda']} | {e['bad_prefix']} |")
    L.append("")
    L.append("`phi6` é o mesmo nome no código para duas condições: φ10 (relação de transição, monitor online) e φ10S "
             "(sequência fixa, monitor sintético). φ8 e φ10 não são avaliáveis no lote: o banco não registra timestamp por passo.\n")

    L.append("## 4. Descrição e fonte dos parâmetros\n")
    L.append("| ID | Descrição | Parâmetros / fonte |")
    L.append("|---|---|---|")
    for e in P.PROPRIEDADES:
        L.append(f"| {e['nome_artigo']} | {e['descricao']} | {e['fonte']} |")
    L.append("")

    L.append("## 5. Classes usadas\n")
    L.append("- **safety**: `G(ψ)`; o \"algo ruim\" é uma única observação fora do permitido (φ7).")
    L.append("- **safety com guarda**: `G(guarda → ψ)`; só obriga enquanto a guarda vale, e fora dela é vacuamente verdadeira (φ1 a φ6 e φ10).")
    L.append("- **resposta com prazo**: `G(gatilho → F≤T resposta)`; o estouro do prazo é um bad prefix (φ8 e φ9).")
    L.append("- **sequência**: o traço tem de ser exatamente a sequência dada; não desviar é safety e terminar é co-safety (φ10S).")
    L.append("- **co-safety**: nenhuma condição do catálogo é co-safety pura.")
    L.append("")
    L.append("A classificação é proposta dos autores e deve ser validada com o orientador.\n")

    L.append("## 6. Proposições mutuamente exclusivas\n")
    for g in P.PROPOSICOES_EXCLUSIVAS:
        L.append(f"- **{g['grupo']}**: nunca valem duas ao mesmo tempo. Variável: {g['variavel']}. "
                 f"Garantia: {g['garantia']}. Teste: `{g['teste']}`.")
    L.append("")
    L.append("Relações que **não** são exclusão:")
    for a, b, porque in P.PROPOSICOES_NAO_EXCLUSIVAS:
        L.append(f"- `{a}` e `{b}`: {porque}.")
    L.append("")

    L.append("## 7. Veredito de 4 valores (B4) por classe\n")
    L.append("Valores: ⊤ = `OK_DEF` (satisfeito, não pode mais ser violado), ⊤p = `OK_PRES` (até agora ok; continuaria ok se o estado se repetisse), "
             "⊥p = `VIOL_PRES` (se o estado se repetir, será violado), ⊥ = `VIOL_DEF` (violação definitiva, *bad prefix*). "
             "Código: `veredito.py` e `c/veredito_b4.c`.\n")
    L.append("| Classe | Violação | Ciclo em andamento, sem violação | Guarda falsa | Fim do ciclo (`done`) |")
    L.append("|---|---|---|---|---|")
    L.append("| safety | ⊥ | ⊤p | — | ⊤ |")
    L.append("| safety com guarda | ⊥ | ⊤p | mantém o veredito anterior | ⊤ |")
    L.append("| resposta com prazo | ⊥ (prazo estourado) | ⊥p se há resposta devida dentro do prazo; ⊤p se nada é devido | — | ⊤ (e φ9 já é ⊤ quando o fim ocorre no prazo) |")
    L.append("| sequência (φ10S) | fora desta fase | — | — | — |")
    L.append("")
    L.append("Um veredito definitivo (⊤ ou ⊥) nunca muda no ciclo. Ciclo interrompido pelo operador não tem `done` e pode terminar em ⊤p ou ⊥p. "
             "O veredito do ciclo é o mínimo dos vereditos das condições, na ordem ⊥ < ⊥p < ⊤p < ⊤.\n")

    L.append("## 8. Guardas explícitas (Fase 3)\n")
    L.append("Código: `guarda.py` e `c/guarda.c`, sobre o núcleo inalterado. Cada condição é lida como `G(guarda → condição)`: "
             "com a guarda desligada nada é acusado, com a guarda ligada o resultado é o da condição sem guarda (provado em `c/harness_guarda.c`).\n")
    L.append("| Condição | Guarda | Desligada quando… | Função guardada |")
    L.append("|---|---|---|---|")
    L.append("| φ1 a φ6 (janela, perda) | `guarda_fase_presente` = at(p) | o traço não passa pela fase p | `check_janela_guardada`, `check_perda_guardada` |")
    L.append("| φ8 (prazo por passo) | `guarda_ativa` = `guarda_prazo` ∧ `guarda_publicacao` | o passo não tem prazo (STANDBY, TRANSIT, P0, P10, P15, P42: limite ≥ 10⁹ s) "
             "ou está na janela de publicação (tempo no passo < Δ = 1 s) | `check_phi8_guardado` |")
    L.append("| φ9 (prazo do ciclo) | `guarda_phi9` = ent(P20) | P20 ainda não ocorreu | `check_phi9_guardado` |")
    L.append("| φ10 (transições) | n ≥ 2 (só no veredito B4) | só há um registro | — |")
    L.append("")
    L.append("O +Δ de 1 s continua somado ao prazo (`t × 1,2 + Δ`). A janela de publicação é a mesma ideia vista como guarda e, como o prazo é sempre ≥ Δ, "
             "não muda nenhum resultado. Entrada anormal (NaN, infinito, estado inválido, passo que nunca saiu) nunca é dispensada pela guarda: o núcleo continua acusando.\n")
    return "\n".join(L)


if __name__ == "__main__":
    txt = gera()
    if "--stdout" in sys.argv:
        sys.stdout.reconfigure(encoding="utf-8")
        print(txt)
    elif "--confere" in sys.argv:
        atual = ""
        if os.path.isfile(SAIDA):
            with open(SAIDA, encoding="utf-8") as f:
                atual = f.read()
        sys.exit(0 if atual == txt else "docs/tabela_propriedades.md desatualizado: rode python gerar_tabela_propriedades.py")
    else:
        os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
        with open(SAIDA, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
        print("gravado:", SAIDA)
