# Conformidade programa do CLP × modelo (v20)

Teste diferencial: o programa do CLP em C (tradução automática do fabricante, cabeçote A0) roda com estímulos aleatórios adaptativos (`conformidade/rand_driver.inc`) e cada troca de passo observada é conferida contra o modelo (`plc_model.py` + `liveness_clp.scan`). Direção: **traços do programa ⊆ modelo** (o modelo é a super-aproximação sobre a qual o ESBMC prova).

- Rodadas (sementes): **32**; tempo simulado analisado: **4.2 h**; trocas de passo conferidas: **2275**.
- Conformes: **2274** (99.96 %); divergências: **1**.

## 1. Por causa da troca

| Causa | Trocas | Divergências |
|---|---:|---:|
| fim do timer | 605 | 0 |
| confirmação (BIC1) | 589 | 0 |
| máquina OK | 297 | 0 |
| emergência | 266 | 0 |
| operador (BPC1) | 229 | 0 |
| P120: botões (abstração conhecida) | 114 | 0 |
| passo desabilitado (pulado) | 82 | 0 |
| fim do timer (falha) | 59 | 1 |
| liberação do vácuo | 27 | 0 |
| condição (vazão parou / falha / timeout) | 7 | 0 |

## 2. Por passo de origem

| Passo | Classe no modelo | Trocas | Divergências |
|---|---|---:|---:|
| P0 | espera sem timer | 297 | 0 |
| P10 | espera sem timer | 402 | 0 |
| P15 | espera sem timer | 354 | 0 |
| P20 | teste cronometrado | 232 | 0 |
| P30 | teste cronometrado | 88 | 0 |
| P40 | teste cronometrado | 205 | 0 |
| P42 | espera sem timer | 31 | 0 |
| P50 | teste cronometrado | 27 | 0 |
| P60 | teste cronometrado | 19 | 0 |
| P70 | teste cronometrado | 15 | 0 |
| P72 | timer fixo | 13 | 0 |
| P80 | condicao com timeout | 10 | 0 |
| P85 | teste cronometrado | 8 | 1 |
| P90 | teste cronometrado | 7 | 0 |
| P100 | timer fixo | 106 | 0 |
| P110 | timer fixo | 150 | 0 |
| P120 | timer e confirmacao do operador | 135 | 0 |
| P130 | timer fixo | 99 | 0 |
| P135 | timer fixo | 77 | 0 |

## 3. Divergências distintas

| # | Divergência | Ocorrências | Exemplo (rodada, t) |
|---:|---|---:|---|
| 1 | P85→P100: permanência x s ≠ timer 4 s | 1 | cob_006, t = 441.9 s |

## 4. Cobertura das arestas do modelo

Arestas do modelo (frontal, com emergência): **51**; exercitadas pelo programa: **42** (82 %).

Não exercitadas: 0→110, 60→0, 70→0, 72→0, 80→0, 85→0, 90→0, 100→0, 100→40.

