# E2 — permanência mínima em φ8 (φ8min), injeção de faltas offline (20/12/2026)

Regra fixada antes de rodar = R3 da linha de base estilo Alla (J5): esperado / 1,2 − 1 s, só passos que saem pelo fim do temporizador,
pela aresta nominal, sem código de falha; P40 com falha (aborto) isento. Base = variante do artigo (P40 condicional + inativos < 1 s).
41 mutantes não equivalentes (9 equivalentes pela regra J3; E10 conta como escapado). Script: analisa_e2_phi8min.py.

| Variante | Específicas | Qualquer detecção | Falsos alarmes no original (66 ciclos) | vs linha de base (26) |
|---|---|---|---|---|
| Artigo (φ8 + φ10 + φ9 no veredito) — reproduzido | 18 (φ8 11, φ10 7) | 26 | 3 (φ9) | só base 8; McNemar p = 0,008 (específicas) |
| + φ8min, φ9 no veredito | 26 (+8 φ8min) | 31 | 3 (φ9) | mesmo conjunto de 26 |
| + φ8min, φ9 como aviso (proposta) | 26 | 26 | 0 | conjuntos idênticos; união 26 |
| Watchdog com mínimo (φ8 + φ8min) | 19 | 19 | 0 | só base 7 |

Novas detecções por φ8min: B01 (P20), B04 (P30), B07 (P40), B14 (P130) — preset ×0,5, por construção;
E01 (P20), E02 (P30), E04 (P110), E07 (P72) — condição removida, NÃO por construção.
Por construção: 15 + 4 = 19 de 26; fora da construção: 3 + 4 = 7 (antes 3).
Escapados (15): A01 A02 A03 A07 A10 A11, B11 B13, C05, D01 D02, E06 E08 E09 E10.
Avisos φ9 (fora do veredito): marcam ainda 5 mutantes que a base não pega, com 3 avisos no original.
