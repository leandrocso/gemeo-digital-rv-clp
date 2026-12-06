# Reanálises LC (06/12/2026)

## Receita A (receita 13): 19703 ciclos avaliados
Condições presentes: janela P20 (φ1), janela_P70, janela P90 (φ6), perda P30 (φ2), perda P60 (φ4), janela P80 (φ5), rótulo 102 (φ7), janela P50 (φ3), phi4, tempo de ciclo (φ9), phi6

- Monitor completo (paradas à parte, inválidos incluídos, como a tabela do artigo): TP 864 | FN 1 | FP 96 | TN 18338 | detecção 99.88% | FP 0.52%
- Monitor completo, sem os dados inválidos (matriz do baseline): TP 864 | FN 1 | FP 93 | TN 18334 | detecção 99.88% | FP 0.50%
- F7, monitor sem φ7 (rótulo 102): TP 864 | FN 1 | FP 96 | TN 18338 | detecção 99.88% | FP 0.52%
  ciclos com φ7 acionada: 56; dentro da matriz TP/FN/FP/TN: 0

### D5. Leave-one-out (tira uma condição; paradas à parte; inválidos incluídos)

| condição retirada | TP | FN | FP | TN | detecção | FP |
|---|---|---|---|---|---|---|
| janela P20 (φ1) | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |
| janela_P70 | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |
| janela P90 (φ6) | 752 | 113 | 96 | 18338 | 86.94% | 0.52% |
| perda P30 (φ2) | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |
| perda P60 (φ4) | 813 | 52 | 96 | 18338 | 93.99% | 0.52% |
| janela P80 (φ5) | 862 | 3 | 96 | 18338 | 99.65% | 0.52% |
| rótulo 102 (φ7) | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |
| janela P50 (φ3) | 646 | 219 | 93 | 18341 | 74.68% | 0.50% |
| phi4 | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |
| tempo de ciclo (φ9) | 864 | 1 | 31 | 18403 | 99.88% | 0.17% |
| phi6 | 864 | 1 | 96 | 18338 | 99.88% | 0.52% |

### D5b. Só uma condição (paradas à parte)

| só a condição | TP | FN | FP |
|---|---|---|---|
| janela P20 (φ1) | 26 | 839 | 6 |
| janela_P70 | 28 | 837 | 1 |
| janela P90 (φ6) | 572 | 293 | 28 |
| perda P30 (φ2) | 71 | 794 | 0 |
| perda P60 (φ4) | 82 | 783 | 0 |
| janela P80 (φ5) | 278 | 587 | 28 |
| rótulo 102 (φ7) | 0 | 865 | 0 |
| janela P50 (φ3) | 621 | 244 | 25 |
| phi4 | 0 | 865 | 0 |
| tempo de ciclo (φ9) | 9 | 856 | 66 |
| phi6 | 0 | 865 | 0 |

### I5. Ablação cumulativa com as paradas à parte em todos os níveis (sem re-rotulagem)

- A' janelas + φ7 + φ9: TP 813 | FN 52 | FP 96 | TN 18338 | detecção 93.99% | FP 0.52%
- B' A' + perdas (φ2, φ4): TP 864 | FN 1 | FP 96 | TN 18338 | detecção 99.88% | FP 0.52%
- D' B' sem φ9: TP 864 | FN 1 | FP 31 | TN 18403 | detecção 99.88% | FP 0.17%

### I6/I7. Monitor e limiares fixos nos mesmos ciclos (sem inválidos)

- monitor: TP 864 | FN 1 | FP 93 | TN 18334 | detecção 99.88% | FP 0.50%
- limiares fixos, MAX aberto (v < MAX): TP 864 | FN 1 | FP 28 | TN 18399 | detecção 99.88% | FP 0.15%
- limiares fixos, MAX fechado (v ≤ MAX, como o CLP): TP 858 | FN 7 | FP 28 | TN 18399 | detecção 99.19% | FP 0.15%

### I15. Ciclos com falha (matriz) em que alguma fase gravou exatamente MAX

total: 16
- detectados só pela janela no MAX (recuperados pela convenção aberta): 6
- detectados também por outra condição: 10
- não detectados mesmo com a convenção aberta: 0
- códigos de falha desses ciclos: {'61': 9, '68': 3, '21': 2, '28': 2}

## Receita B (receita 39): 32036 ciclos avaliados
Condições presentes: janela P20 (φ1), janela P90 (φ6), perda P30 (φ2), perda P60 (φ4), janela P80 (φ5), rótulo 102 (φ7), janela P50 (φ3), phi4, tempo de ciclo (φ9), phi6

- Monitor completo (paradas à parte, inválidos incluídos, como a tabela do artigo): TP 1328 | FN 3 | FP 170 | TN 30050 | detecção 99.77% | FP 0.56%
- Monitor completo, sem os dados inválidos (matriz do baseline): TP 1328 | FN 3 | FP 170 | TN 30044 | detecção 99.77% | FP 0.56%
- F7, monitor sem φ7 (rótulo 102): TP 1328 | FN 3 | FP 170 | TN 30050 | detecção 99.77% | FP 0.56%
  ciclos com φ7 acionada: 96; dentro da matriz TP/FN/FP/TN: 0

### D5. Leave-one-out (tira uma condição; paradas à parte; inválidos incluídos)

| condição retirada | TP | FN | FP | TN | detecção | FP |
|---|---|---|---|---|---|---|
| janela P20 (φ1) | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| janela P90 (φ6) | 1246 | 85 | 162 | 30058 | 93.61% | 0.54% |
| perda P30 (φ2) | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| perda P60 (φ4) | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| janela P80 (φ5) | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| rótulo 102 (φ7) | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| janela P50 (φ3) | 1328 | 3 | 169 | 30051 | 99.77% | 0.56% |
| phi4 | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |
| tempo de ciclo (φ9) | 1328 | 3 | 34 | 30186 | 99.77% | 0.11% |
| phi6 | 1328 | 3 | 170 | 30050 | 99.77% | 0.56% |

### D5b. Só uma condição (paradas à parte)

| só a condição | TP | FN | FP |
|---|---|---|---|
| janela P20 (φ1) | 29 | 1302 | 0 |
| janela P90 (φ6) | 1216 | 115 | 33 |
| perda P30 (φ2) | 125 | 1206 | 0 |
| perda P60 (φ4) | 181 | 1150 | 0 |
| janela P80 (φ5) | 751 | 580 | 11 |
| rótulo 102 (φ7) | 0 | 1331 | 0 |
| janela P50 (φ3) | 583 | 748 | 22 |
| phi4 | 0 | 1331 | 0 |
| tempo de ciclo (φ9) | 8 | 1323 | 142 |
| phi6 | 0 | 1331 | 0 |

### I5. Ablação cumulativa com as paradas à parte em todos os níveis (sem re-rotulagem)

- A' janelas + φ7 + φ9: TP 1328 | FN 3 | FP 170 | TN 30050 | detecção 99.77% | FP 0.56%
- B' A' + perdas (φ2, φ4): TP 1328 | FN 3 | FP 170 | TN 30050 | detecção 99.77% | FP 0.56%
- D' B' sem φ9: TP 1328 | FN 3 | FP 34 | TN 30186 | detecção 99.77% | FP 0.11%

### I6/I7. Monitor e limiares fixos nos mesmos ciclos (sem inválidos)

- monitor: TP 1328 | FN 3 | FP 170 | TN 30044 | detecção 99.77% | FP 0.56%
- limiares fixos, MAX aberto (v < MAX): TP 1328 | FN 3 | FP 34 | TN 30180 | detecção 99.77% | FP 0.11%
- limiares fixos, MAX fechado (v ≤ MAX, como o CLP): TP 1324 | FN 7 | FP 34 | TN 30180 | detecção 99.47% | FP 0.11%

### I15. Ciclos com falha (matriz) em que alguma fase gravou exatamente MAX

total: 12
- detectados só pela janela no MAX (recuperados pela convenção aberta): 4
- detectados também por outra condição: 8
- não detectados mesmo com a convenção aberta: 0
- códigos de falha desses ciclos: {'61': 3, '21': 5, '28': 4}

## I4. Diferença Receita A − Receita B (bootstrap por bloco de revisão, 2000 reamostragens, sem inválidos)

- detecção: A 864/865, B 1328/1331; diferença 0.11 pp, IC95 [-0.24; 0.48]
- falso positivo: A 93/18427, B 170/30214; diferença -0.06 pp, IC95 [-0.32; 0.24]
- blocos: A 171, B 121
