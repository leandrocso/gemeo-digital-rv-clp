# Injecao de falhas v25 -- comparacao das variantes do monitor (config 'rodada')

Mesmos logs da campanha v23 (50 mutantes + original, 6 scripts); so o monitor muda. Gerado por compara_variantes.py.

| variante | detectados / nao equivalentes | especificos | alarmes no original | ciclos do original com alarme | alarmes por propriedade |
|---|---|---|---|---|---|
| v23_reproducao | 31 / 40 | 14 | 17 | 11 de 66 | φ10@P100: 2, φ10@P30: 3, φ8@P40: 9, φ9@PNone: 3 |
| p40_condicional | 29 / 40 | 18 | 8 | 8 de 66 | φ10@P100: 2, φ10@P30: 3, φ9@PNone: 3 |
| inativos_1s | 31 / 40 | 14 | 12 | 9 de 66 | φ8@P40: 9, φ9@PNone: 3 |
| p40_condicional_inativos_1s | 26 / 40 | 18 | 3 | 3 de 66 | φ9@PNone: 3 |
| p40_sem_prazo_inativos_1s | 25 / 40 | 15 | 3 | 3 de 66 | φ9@PNone: 3 |
| watchdog_v23 | 29 / 40 | 7 | 9 | 9 de 66 | φ8@P40: 9 |
| watchdog_corrigido | 11 / 40 | 11 | 0 | 0 de 66 | nenhum |
| _verificacao_codigo_v23 | 31 / 40 | 14 | 17 | 11 de 66 | φ10@P100: 2, φ10@P30: 3, φ8@P40: 9, φ9@PNone: 3 |

Esperado em v23_reproducao (resumo.md da v23): 31 detectados de 40 nao equivalentes, 14 especificos, 17 alarmes em 11 de 66 ciclos.
Se v23_reproducao nao bater, NAO use as outras linhas: avise antes de mexer no artigo.
