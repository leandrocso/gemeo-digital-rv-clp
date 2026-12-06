# Conformidade programa do CLP × modelo (v20)

Teste diferencial: o programa do CLP em C (tradução automática do fabricante, cabeçote A0) roda com estímulos aleatórios adaptativos (`conformidade/rand_driver.inc`) e cada troca de passo observada é conferida contra o modelo (`plc_model.py` + `liveness_clp.scan`). Direção: **traços do programa ⊆ modelo** (o modelo é a super-aproximação sobre a qual o ESBMC prova).

- Rodadas (sementes): **32**; tempo simulado analisado: **4.1 h**; trocas de passo conferidas: **2275**.
- Conformes: **2272** (99.87 %); divergências: **3**.

## 1. Por causa da troca

| Causa | Trocas | Divergências |
|---|---:|---:|
| fim do timer | 615 | 0 |
| confirmação (BIC1) | 575 | 0 |
| máquina OK | 298 | 0 |
| emergência | 267 | 0 |
| operador (BPC1) | 223 | 0 |
| P120: botões (abstração conhecida) | 105 | 0 |
| passo desabilitado (pulado) | 84 | 0 |
| fim do timer (falha) | 74 | 3 |
| liberação do vácuo | 24 | 0 |
| condição (vazão parou / falha / timeout) | 10 | 0 |

## 2. Por passo de origem

| Passo | Classe no modelo | Trocas | Divergências |
|---|---|---:|---:|
| P0 | espera sem timer | 298 | 0 |
| P10 | espera sem timer | 383 | 0 |
| P15 | espera sem timer | 332 | 0 |
| P20 | teste cronometrado | 241 | 0 |
| P30 | teste cronometrado | 112 | 0 |
| P40 | teste cronometrado | 219 | 0 |
| P42 | espera sem timer | 29 | 0 |
| P50 | teste cronometrado | 24 | 0 |
| P60 | teste cronometrado | 20 | 0 |
| P70 | teste cronometrado | 18 | 0 |
| P72 | timer fixo | 16 | 0 |
| P80 | condicao com timeout | 11 | 0 |
| P85 | teste cronometrado | 7 | 2 |
| P90 | teste cronometrado | 5 | 0 |
| P100 | timer fixo | 119 | 1 |
| P110 | timer fixo | 155 | 0 |
| P120 | timer e confirmacao do operador | 140 | 0 |
| P130 | timer fixo | 85 | 0 |
| P135 | timer fixo | 61 | 0 |

## 3. Divergências distintas

| # | Divergência | Ocorrências | Exemplo (rodada, t) |
|---:|---|---:|---|
| 1 | P85→P100: permanência x s ≠ timer 4 s | 1 | cob_003, t = 343.12 s |
| 2 | P100→P40: fim do timer: programa vai a 40 com falha 102, modelo prevê 110 | 1 | conf_016, t = 371.45 s |
| 3 | P85→P100: permanência x s ≠ timer 2 s | 1 | conf_017, t = 200.95 s |

## 4. Cobertura das arestas do modelo

Arestas do modelo (frontal, com emergência): **51**; exercitadas pelo programa: **45** (88 %).

Não exercitadas: 0→110, 70→0, 72→0, 80→0, 85→0, 90→0.

