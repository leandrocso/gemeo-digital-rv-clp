# S4. Prazos de φ8 e arestas de φ10 (circuito frontal)

Fonte: `monitor/plc_model.py`, extraído da listagem do programa e conferido contra a tradução em C.

## Prazos (φ8)

Limite = 1,2 · Tp + Δ, com Δ = 1 s (TMR_DV_PASSO_DELAY). Margem de 20% = decisão de engenharia.

| Passo | Tp | Origem |
|---|---|---|
| P20 | campo TEMPO da receita | receita |
| P30 | campo TEMPO da receita | receita |
| P50 | campo TEMPO da receita | receita |
| P60 | campo TEMPO da receita | receita |
| P70 | campo TEMPO da receita | receita |
| P80 | campo TEMPO da receita | receita |
| P85 | campo TEMPO da receita | receita |
| P90 | campo TEMPO da receita | receita |
| P100 | campo TEMPO da receita (em ms) | receita |
| P40 | 5 s | temporizador fixo do programa |
| P72 | 10 s | temporizador fixo do programa |
| P110 | 2 s | temporizador fixo do programa |
| P130 | 15 s | temporizador fixo do programa |
| P135 | 3 s | temporizador fixo do programa |

Sem prazo: P0, P10, P15, P42, P120 (P120 espera a confirmação do operador depois do temporizador de 5 s).

## Arestas (φ10)

Nominais (18): 10→15, 15→20, 20→30, 30→40, 40→42, 42→50, 50→60, 60→70, 70→72, 72→80, 80→85, 85→90, 90→100, 100→110, 110→120, 120→130, 130→135, 135→10

Desvio (15): 0→10, 0→110, 15→10, 20→40, 50→40, 60→40, 70→40, 100→40, 40→100, 40→110, 42→100, 72→100, 80→100, 85→100, 120→15

Emergência, MAQUINA_OK = 0 (18): 10→0, 15→0, 20→0, 30→0, 40→0, 42→0, 50→0, 60→0, 70→0, 72→0, 80→0, 85→0, 90→0, 100→0, 110→0, 120→0, 130→0, 135→0

Total: 51 transições.

Traseira, modo sangria (fora do modelo de vivacidade): 80→90, 120→80.

Passos nunca ativados (destino inválido): P105, P106, P132. Passos saltáveis (fecho E*): P42, P72 e as fases desativadas na receita.
