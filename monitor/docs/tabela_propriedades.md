# Catálogo de condições do monitor

*Gerado por `gerar_tabela_propriedades.py` a partir de `propriedades.py`. Não editar à mão.*

## 1. Tabela para o artigo (ID, fórmula LTLf, classe)

| ID | Condição LTLf | Classe |
|---|---|---|
| φ1 | `G( at(P20) → MIN_P20 ≤ v < MAX_P20 )` | safety com guarda |
| φ2 | `G( at(P30) → v ≤ TARGET_P30 )` | safety com guarda |
| φ3 | `G( at(P50) → MIN_P50 ≤ v < MAX_P50 )` | safety com guarda |
| φ4 | `G( at(P60) → v ≤ TARGET_P60 )` | safety com guarda |
| φ5 | `G( at(P80) → MIN_P80 ≤ v < MAX_P80 )` | safety com guarda |
| φ6 | `G( at(P90) → MIN_P90 ≤ v < MAX_P90 )` | safety com guarda |
| φ7 | `G( ciclo → ID_FALHA ≠ c102 )` | safety |
| φ8 | `⋀ p∈Pt  G( ent(p) → F≤(1,2·T_p + Δ) sai(p) )` | resposta com prazo (safety) |
| φ9 | `G( ent(P20) → F≤Tc ent(Pfim) )` | resposta com prazo (safety) |
| φ10 | `at(P10) ∧ G( ( at(a) ∧ X⊤ ) → X ⋁ b∈E*(a) at(b) )` | safety com guarda |
| φ10S | `at(s1) ∧ X at(s2) ∧ … ∧ X^(n−1) at(sn) ∧ X^n fim` | sequência (safety + co-safety) |

Notação: `at(p)` = o passo do registro é p; `ent(p)` e `sai(p)` = entrada e saída do passo p; `v` = valor medido; `F≤T` = eventualmente em até T segundos; `X` = próximo registro (forma forte). φ1, φ3, φ5 e φ6 têm a mesma forma e podem ser agrupadas numa só linha, como na Tabela II do artigo.

## 2. Por que φ8 e φ9 (prazos) são safety e não liveness

Vivacidade pura ("o passo acaba terminando") nunca é refutada por um traço finito: sempre resta a chance de o passo terminar depois; sem prazo, só se confirma no fim, o que seria co-safety. Com prazo, "acaba" vira "em até T segundos": se o relógio passa de T e o passo continua aberto, existe um prefixo finito do traço, o *bad prefix*, que nenhuma continuação conserta, porque o tempo só cresce. Ter bad prefix é a definição de safety. É a diferença entre "a prensa tem de abrir" (nunca se dá como falha) e "a prensa tem de abrir em 5 s" (passou de 5 s fechada, falhou, aconteça o que acontecer depois). Por isso o monitor online acusa no instante em que o prazo estoura, e a acusação é irrevogável.

## 3. Mapa completo: nome no código, funções, guarda e bad prefix

| ID | Nome no código | Função em C | Função em Python | Avaliada em | Guarda (checagem suspensa quando…) | Bad prefix |
|---|---|---|---|---|---|---|
| φ1 | `janela_P20` | `check_janela_na_fase` | `monitor_core.check_janela_na_fase` | lote, sintetico, online | at(P20) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P20 com v fora de [MIN, MAX) |
| φ2 | `perda_P30` | `check_perda_maxima` | `monitor_core.check_perda_maxima` | lote, sintetico, online | at(P30) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P30 com perda v acima de TARGET |
| φ3 | `phi3` | `check_janela_na_fase` | `monitor_core.check_janela_na_fase` | lote, sintetico, online | at(P50) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P50 com v fora de [MIN, MAX) |
| φ4 | `perda_P60` | `check_perda_maxima` | `monitor_core.check_perda_maxima` | lote, sintetico, online | at(P60) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P60 com perda v acima de TARGET |
| φ5 | `phi1` | `check_janela_na_fase` | `monitor_core.check_janela_na_fase` | lote, sintetico, online | at(P80) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P80 com v fora de [MIN, MAX) |
| φ6 | `janela_P90` | `check_janela_na_fase` | `monitor_core.check_janela_na_fase` | lote, sintetico, online | at(P90) falso: em qualquer outro passo, inclusive STANDBY e TRANSIT, a condição vale vacuamente (checagem suspensa); guarda explícita: guarda_fase_presente | um registro em P90 com v fora de [MIN, MAX) |
| φ7 | `phi2` | `check_falha_nao_reportada` | `monitor_core.check_falha_nao_reportada` | lote, sintetico | nenhuma (vale em todo o ciclo) | o registro do ciclo com ID_FALHA = c102 |
| φ8 | `phi4` | `check_phi4_duracao_fases` | `monitor_core.check_phi4_duracao_fases` | sintetico, online | guarda_ativa(p) = 0 em passo sem prazo no CLP (P0, P10, P15, P42 — STANDBY, TRANSIT e esperas) e na janela de publicação (tempo no passo < Δ = 1 s): não geram obrigação; o +Δ já está somado ao prazo, então a janela não muda resultado | o passo p aberto com o relógio além de 1,2·T_p + Δ sem sai(p) (ou saída depois do prazo) |
| φ9 | `phi5` | `check_phi5_duracao_ciclo` | `monitor_core.check_phi5_duracao_ciclo` | lote, sintetico, online | guarda_phi9 = ent(P20): antes dela não há obrigação (STANDBY e TRANSIT ficam de fora do trecho) | o relógio passa de Tc desde ent(P20) sem ent(Pfim) |
| φ10 | `phi6` | `check_transicoes_validas` | `monitor_core.check_transicoes_validas` | online | at(a) ∧ X⊤: o último registro (sem próximo) não gera obrigação; P42/P72 e passos desativados da receita ficam fechados em E*(a), porque o PC não os observa | um par consecutivo (a, b) com b ∉ E*(a), ou o ciclo não começar em P10 |
| φ10S | `phi6` | `check_phi6_sequencia_ativa` | `monitor_core.check_phi6_sequencia_ativa` | sintetico | nenhuma (a sequência inteira é a obrigação) | o primeiro registro que difere da sequência (o 'fim' ausente é a parte co-safety) |

`phi6` é o mesmo nome no código para duas condições: φ10 (relação de transição, monitor online) e φ10S (sequência fixa, monitor sintético). φ8 e φ10 não são avaliáveis no lote: o banco não registra timestamp por passo.

## 4. Descrição e fonte dos parâmetros

| ID | Descrição | Parâmetros / fonte |
|---|---|---|
| φ1 | Pressurização (P20): o valor fica dentro da janela da receita. | MIN e MAX da receita, por circuito; limite superior aberto (v < MAX) |
| φ2 | Teste de pressão (P30): a perda não passa do TARGET (perda máxima tolerada). | TARGET = perda máxima (programa do CLP), por circuito; limite fechado (v ≤ TARGET) |
| φ3 | Primeiro vácuo (P50): o valor fica dentro da janela da receita. | MIN e MAX da receita, por circuito; limite superior aberto (v < MAX) |
| φ4 | Teste de vácuo (P60): a perda não passa do TARGET (perda máxima tolerada). | TARGET = perda máxima (programa do CLP), por circuito; limite fechado (v ≤ TARGET) |
| φ5 | Carga (P80): o valor fica dentro da janela da receita. | MIN e MAX da receita, por circuito; limite superior aberto (v < MAX) |
| φ6 | Teste hidráulico (P90): o valor fica dentro da janela da receita. | MIN e MAX da receita, por circuito; limite superior aberto (v < MAX) |
| φ7 | O ciclo não relatou parada do operador no nivelamento (código 102); é sobre o rótulo, não sobre uma medição. | c102 = código de parada no nivelamento (30 dianteiro, 70 traseiro; tab_falhas_processo) |
| φ8 | Cada passo termina dentro do prazo (tempo esperado × margem + folga de publicação). | T_p = TEMPO da receita ou temporizador do CLP; margem 20 % e Δ = 1 s (decisões de engenharia) |
| φ9 | O trecho automático do ciclo (P20 até o fim) termina dentro do prazo. | Tc calibrado no lote (p99 × 1,10 dos ciclos sem falha; TEMPOTESTE como proxy); Pfim = P110 no online |
| φ10 | Todo par de passos consecutivos é uma aresta do grafo do CLP; o ciclo começa em P10. | arestas extraídas do programa do CLP (plc_model.py), por circuito |
| φ10S | O traço percorre exatamente a sequência ativa da receita (monitor sintético). | sequência derivada do campo ATIVO da receita |

## 5. Classes usadas

- **safety**: `G(ψ)`; o "algo ruim" é uma única observação fora do permitido (φ7).
- **safety com guarda**: `G(guarda → ψ)`; só obriga enquanto a guarda vale, e fora dela é vacuamente verdadeira (φ1 a φ6 e φ10).
- **resposta com prazo**: `G(gatilho → F≤T resposta)`; o estouro do prazo é um bad prefix (φ8 e φ9).
- **sequência**: o traço tem de ser exatamente a sequência dada; não desviar é safety e terminar é co-safety (φ10S).
- **co-safety**: nenhuma condição do catálogo é co-safety pura.

A classificação é proposta dos autores e deve ser validada com o orientador.

## 6. Proposições mutuamente exclusivas

- **at(p), p entre as 13 fases do monitor lote/sintético (Phase: STANDBY, TRANSIT, P20 … PROCESS_END)**: nunca valem duas ao mesmo tempo. Variável: estado do registro: um só inteiro por registro (states[i], índices 0 a 12). Garantia: por construção (uma variável, uma igualdade por passo) e por teste: Phase sem sinônimos e índices iguais aos #define IDX_* de monitor_core.h. Teste: `tests/test_catalogo.py::test_exclusao_mutua_phase`.
- **at(p), p entre os 22 passos do CLP (online: P0, P10, P15, P20 … P135)**: nunca valem duas ao mesmo tempo. Variável: passo do registro: um só inteiro por registro (plc_model.PASSOS → índice denso 0 a 21). Garantia: por construção e por teste: PASSOS sem repetição e IDX bijetivo. Teste: `tests/test_catalogo.py::test_exclusao_mutua_passos_clp`.

Relações que **não** são exclusão:
- `sai(p)` e `ent(q)`: q sucessor de p: a troca de passo é um só instante, então os dois eventos podem coincidir; por isso nenhuma restrição de exclusão é imposta entre eles.
- `ent(p)` e `at(p)`: ent(p) ocorre no início do registro e at(p) vale durante todo ele (ent(p) ⇒ at(p)).

## 7. Veredito de 4 valores (B4) por classe

Valores: ⊤ = `OK_DEF` (satisfeito, não pode mais ser violado), ⊤p = `OK_PRES` (até agora ok; continuaria ok se o estado se repetisse), ⊥p = `VIOL_PRES` (se o estado se repetir, será violado), ⊥ = `VIOL_DEF` (violação definitiva, *bad prefix*). Código: `veredito.py` e `c/veredito_b4.c`.

| Classe | Violação | Ciclo em andamento, sem violação | Guarda falsa | Fim do ciclo (`done`) |
|---|---|---|---|---|
| safety | ⊥ | ⊤p | — | ⊤ |
| safety com guarda | ⊥ | ⊤p | mantém o veredito anterior | ⊤ |
| resposta com prazo | ⊥ (prazo estourado) | ⊥p se há resposta devida dentro do prazo; ⊤p se nada é devido | — | ⊤ (e φ9 já é ⊤ quando o fim ocorre no prazo) |
| sequência (φ10S) | fora desta fase | — | — | — |

Um veredito definitivo (⊤ ou ⊥) nunca muda no ciclo. Ciclo interrompido pelo operador não tem `done` e pode terminar em ⊤p ou ⊥p. O veredito do ciclo é o mínimo dos vereditos das condições, na ordem ⊥ < ⊥p < ⊤p < ⊤.

## 8. Guardas explícitas (Fase 3)

Código: `guarda.py` e `c/guarda.c`, sobre o núcleo inalterado. Cada condição é lida como `G(guarda → condição)`: com a guarda desligada nada é acusado, com a guarda ligada o resultado é o da condição sem guarda (provado em `c/harness_guarda.c`).

| Condição | Guarda | Desligada quando… | Função guardada |
|---|---|---|---|
| φ1 a φ6 (janela, perda) | `guarda_fase_presente` = at(p) | o traço não passa pela fase p | `check_janela_guardada`, `check_perda_guardada` |
| φ8 (prazo por passo) | `guarda_ativa` = `guarda_prazo` ∧ `guarda_publicacao` | o passo não tem prazo (STANDBY, TRANSIT, P0, P10, P15, P42: limite ≥ 10⁹ s) ou está na janela de publicação (tempo no passo < Δ = 1 s) | `check_phi8_guardado` |
| φ9 (prazo do ciclo) | `guarda_phi9` = ent(P20) | P20 ainda não ocorreu | `check_phi9_guardado` |
| φ10 (transições) | n ≥ 2 (só no veredito B4) | só há um registro | — |

O +Δ de 1 s continua somado ao prazo (`t × 1,2 + Δ`). A janela de publicação é a mesma ideia vista como guarda e, como o prazo é sempre ≥ Δ, não muda nenhum resultado. Entrada anormal (NaN, infinito, estado inválido, passo que nunca saiu) nunca é dispensada pela guarda: o núcleo continua acusando.
