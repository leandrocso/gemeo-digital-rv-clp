# J3: equivalencia automatica (10 mutantes antes equivalentes)

Criterio: trocas de passo (instante, de, para) identicas ao original nos 6 scripts fixos e nos 32 do hold-out v2.

Continuam equivalentes: **9 de 10**; tambem com codigos de falha identicos: 7.

| Id | Fixos div. | Hold-out rodados | Hold-out troca div. | Hold-out so falha div. | Equivalente | Primeira divergencia |
|---|---:|---:|---:|---:|---|---|
| A04 | 0 | 32 | 0 | 3 | sim | cob_006: so codigo de falha difere (evento 1) |
| A05 | 0 | 32 | 0 | 0 | sim |  |
| A06 | 0 | 32 | 0 | 0 | sim |  |
| A08 | 0 | 32 | 0 | 0 | sim |  |
| A09 | 0 | 32 | 0 | 0 | sim |  |
| C06 | 0 | 32 | 0 | 0 | sim |  |
| D03 | 0 | 32 | 0 | 0 | sim |  |
| D04 | 0 | 32 | 0 | 3 | sim | cob_007: so codigo de falha difere (evento 3) |
| D05 | 0 | 32 | 0 | 0 | sim |  |
| E10 | 0 | 32 | 1 | 0 | NAO | conf_011: troca 54: original TR,542140,60,40 / mutante TR,542140,60,70 |
