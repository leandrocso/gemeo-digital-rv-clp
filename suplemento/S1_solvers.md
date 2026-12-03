# Comparação de solvers no ESBMC 8.5.0 (Linux): z3 × bitwuzla

Mesma versão do ESBMC e mesmos arquivos; só muda o solver (`--z3`, `--bitwuzla`). Limite de 900 s por execução. Leitura: **TO/MO/sem veredito = inconclusivo** (não é discordância); discordância seria um solver provar e o outro refutar a mesma coisa.

## 1. Suítes de provas (guarda, Fase 4, B4, v19)

| Arq. | Seção | z3: veredito (props) | bitwuzla: veredito (props) | z3 s | bitwuzla s |
|---|---|---|---|---|---|
| 02 | 1) Teste diferencial (casos reais: janela+perda+phi2+phi5) | OK (123) | OK (123) | 3137 | 2310 |
| 02 | 2) phi1/phi3/janela_P20/janela_P90 (check_janela_na_fase, simbolico) | OK (37) | OK (37) | 196 | 9 |
| 02 | 2b) perda_P30/perda_P60 (check_perda_maxima, simbolico) | OK (38) | OK (38) | 25 | 2 |
| 02 | 3) phi2 (check_falha_nao_reportada, simbolico) | OK (8) | OK (8) | 4 | 1 |
| 02 | 4b) phi4 COMPLETUDE (check_phi4_duracao_fases, indice simbolico k) | OK (43) | sem resposta (None) | 312 | 566 |
| 02 | 5) phi5 (check_phi5_duracao_ciclo, simbolico) | OK (65) | sem resposta (None) | 85 | 564 |
| 02 | 6) phi6 (check_phi6_sequencia_ativa, simbolico) | OK (35) | OK (35) | 109 | 9 |
| 02 | 7) phi6 ONLINE -- transicoes do CLP (check_transicoes_validas, simboli | OK (72) | OK (72) | 156 | 160 |
| 02 | 8) NaN e infinito = violacao (janela, perda, phi4, phi5 -- simbolico,  | OK (60) | OK (60) | 6 | 4 |
| 03 | B1) combinadores B4 (safety, guarded_safety, resposta_com_prazo; irrev | OK (22) | OK (22) | 1 | 1 |
| 03 | B2.1) janela sobre o traco (phi1/3/5/6) | OK (30) | OK (30) | 3 | 2 |
| 03 | B2.2) perda sobre o traco (phi2/4) | OK (30) | OK (30) | 2 | 1 |
| 03 | B2.3) phi7 sobre o ciclo | OK (9) | OK (9) | 1 | 1 |
| 03 | B2.4) phi8 (prazo por passo) sobre o traco | OK (48) | OK (48) | 87 | 8 |
| 03 | B2.5) phi9 (prazo do ciclo) sobre o traco | OK (55) | OK (55) | 51 | 5 |
| 03 | B2.6) phi10 (transicoes) sobre o traco | OK (39) | OK (39) | 27 | 22 |
| 03 | B3.1) irrevogabilidade sobre o prefixo: janela | OK (32) | OK (32) | 8 | 3 |
| 03 | B3.4) irrevogabilidade sobre o prefixo: phi8 (MAX_N=2, NUM_EST=3) | TO (None) | sem resposta (None) | 1024 | 454 |
| 03 | B3.5) irrevogabilidade sobre o prefixo: phi9 (MAX_N=2, NUM_EST=3) | TO (None) | sem resposta (None) | 900 | 801 |
| 03 | B3.6) irrevogabilidade sobre o prefixo: phi10 | OK (41) | OK (41) | 60 | 80 |
| 03 | B4.0) diferencial Python x C: combinadores (todas as combinacoes) | OK (13) | OK (13) | 8 | 8 |
| 03 | B4.1) diferencial Python x C: janela | OK (16) | OK (16) | 37 | 47 |
| 03 | B4.2) diferencial Python x C: perda | OK (16) | OK (16) | 47 | 44 |
| 03 | B4.3) diferencial Python x C: phi7 | OK (8) | OK (8) | 11 | 8 |
| 03 | B4.4) diferencial Python x C: phi8 | TO (None) | TO (None) | 900 | 900 |
| 03 | B4.5) diferencial Python x C: phi9 | OK (35) | OK (35) | 88 | 118 |
| 03 | B4.6) diferencial Python x C: phi10 | OK (21) | OK (21) | 485 | 617 |
| 04 | G1) as guardas como funcoes puras (prazo, janela de publicacao de 1 s, | OK (8) | OK (8) | 2 | 1 |
| 04 | G2) janela e perda: guarda desligada nao acusa; resultado igual ao do  | OK (31) | OK (31) | 5 | 2 |
| 04 | G3) phi8 numa posicao: dispensada -> o nucleo nao acusa; janela de 1 s | OK (36) | OK (36) | 19 | 1 |
| 04 | G4) phi8 no traco: check_phi8_guardado == check_phi4_duracao_fases | OK (44) | OK (44) | 69 | 12 |
| 04 | G5) phi9: sem ent(P20) nao acusa; check_phi9_guardado == check_phi5_du | OK (39) | OK (39) | 17 | 4 |
| 05 | F1) phi8: fronteira exata do prazo (violado <=> duracao > limite; dur  | OK (15) | OK (15) | 4 | 0 |
| 05 | F2) guarda de phi9 == ent(P20) (definicao exata da guarda) | OK (10) | OK (10) | 1 | 1 |

- **z3**: 31 de 34 seções com veredito OK; sem veredito: 03/B3.4) irrevogabilidade sobre, 03/B3.5) irrevogabilidade sobre, 03/B4.4) diferencial Python x C.
- **bitwuzla**: 29 de 34 seções com veredito OK; sem veredito: 02/4b) phi4 COMPLETUDE (check_p, 02/5) phi5 (check_phi5_duracao_, 03/B3.4) irrevogabilidade sobre, 03/B3.5) irrevogabilidade sobre, 03/B4.4) diferencial Python x C.

## 2. Liveness no modelo do CLP (grupos A–E, `rodar_liveness.py`)

| Solver | Execuções | Conferem com o espelho Python | TO | Tempo total (s) |
|---|---:|---:|---:|---:|
| z3 | 69 | 66 | 3 | 8300 |
| bitwuzla | 69 | 69 | 0 | 2468 |

Execuções em que os solvers não terminaram igual:

| Grupo | Teste | K | z3 (obtido, s) | bitwuzla (obtido, s) |
|---|---|---:|---|---|
| A | prova | 20 | TO (900.1) | OK (635.8) |
| C | mut_P80 | 32 | TO (900.0) | OK (166.1) |
| C | mut_P80 | 33 | TO (900.1) | falha (194.9) |

## 3. Mutação do monitor (14 mutantes)

| Mutante | z3 | bitwuzla |
|---|---|---|
| M1 | morto | morto |
| M1b | morto | morto |
| M2 | morto | morto |
| M2b | morto | morto |
| M3 | morto | morto |
| M4 | TO | morto |
| M5 | morto | morto |
| M5b | morto | morto |
| M5c | sobreviveu | sobreviveu |
| M6 | morto | morto |
| M7 | morto | morto |
| M7b | morto | morto |
| M7c | morto | morto |
| M7d | morto | morto |

- **z3**: 12 de 14 mortos; sobreviventes: ['M5c']; controles sem PASSOU (código original): nenhum; tempo 1352.3 s.
- **bitwuzla**: 13 de 14 mortos; sobreviventes: ['M5c']; controles sem PASSOU (código original): {'phi4_compl': 'INVALIDO'}; tempo 644.4 s.

## 4. Mutantes da Fase 4 (2 mutantes)

| Mutante | z3 | bitwuzla |
|---|---|---|
| M4 | morto | morto |
| M5c | morto | morto |

- **z3**: 2 de 2 mortos; sobreviventes: []; controles sem PASSOU (código original): nenhum; tempo 6.7 s.
- **bitwuzla**: 2 de 2 mortos; sobreviventes: []; controles sem PASSOU (código original): nenhum; tempo 2.3 s.

## 5. Varredura de k (provas limitadas por k, com tempo e memória)

| Solver | Pontos | OK | falha | TO | MO/outros | Tempo total (s) |
|---|---:|---:|---:|---:|---:|---:|
| z3 | 54 | 43 | 9 | 2 | 0 | 8948 |
| bitwuzla | 54 | 30 | 8 | 2 | 14 | 4594 |

Pontos em que os solvers terminaram diferente:

| Família | Id | K | z3 (resultado, s, MB) | bitwuzla (resultado, s, MB) |
|---|---|---:|---|---|
| mutante | M3 | 12 | falha (448.4, 318) | TO (900.1, 1010) |
| varredura | janela | 12 | OK (262.5, 139) | ERRO (368.0, 3166) |
| varredura | janela | 16 | OK (441.2, 173) | MO (100.5, 4108) |
| varredura | janela | 22 | TO (900.1, 191) | n/r (, ) |
| varredura | phi4_compl | 12 | OK (763.2, 383) | n/r (, ) |
| varredura | phi4_compl | 16 | TO (900.1, 596) | n/r (, ) |
| varredura | phi4_compl | 2 | OK (62.4, 185) | ERRO (225.5, 3564) |
| varredura | phi4_compl | 4 | OK (389.4, 271) | MO (181.9, 4171) |
| varredura | phi4_compl | 8 | OK (260.6, 366) | n/r (, ) |
| varredura | phi5 | 12 | OK (114.7, 165) | n/r (, ) |
| varredura | phi5 | 16 | OK (180.1, 190) | n/r (, ) |
| varredura | phi5 | 2 | OK (38.5, 132) | MO (552.5, 4097) |
| varredura | phi5 | 22 | OK (429.1, 249) | n/r (, ) |
| varredura | phi5 | 4 | OK (38.4, 148) | n/r (, ) |
| varredura | phi5 | 8 | OK (63.4, 167) | n/r (, ) |
| varredura | transicoes | 12 | OK (653.4, 385) | TO (900.2, 901) |

## 6. Isolamento dos casos em que o solver encerrou sem resposta

Cada caso roda sozinho num contêiner com **12 GB** de memória e limite de 900 s; o pico é o maior RSS do `esbmc` (amostra de 1 s). **MO** = o kernel matou o `esbmc` por falta de memória (rc = 137).

| Caso | Solver | Veredito | Tempo | Pico de memória (MB) |
|---|---|---|---|---:|
| 4b_phi4_completude | bitwuzla | MO (morto pelo kernel, rc=137) | 222 s | 12253 |
| 5_phi5 | bitwuzla | MO (morto pelo kernel, rc=137) | 142 s | 12255 |
| B3.4_phi8 | bitwuzla | MO (morto pelo kernel, rc=137) | 209 s | 12254 |
| B3.5_phi9 | bitwuzla | MO (morto pelo kernel, rc=137) | 179 s | 12254 |

## 7. Concordância

**Nenhuma discordância**: em todas as comparações em que os dois solvers deram resposta, as respostas foram iguais. Onde um deles não respondeu (TO, MO ou sem veredito), isso é limite de recurso do solver, não contradição.

