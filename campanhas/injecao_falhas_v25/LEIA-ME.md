# Injeção de falhas v25 (D4 do parecer v24)

**O que é:** a mesma campanha da v23 (50 mutantes + original, 6 scripts), reanalisada com o monitor corrigido. Os logs de troca de passo
gravados no Docker em 21–22/11 não dependem do monitor, então **não é preciso rodar o CLP de novo**: só Python, sem Docker e sem rede.

**Como rodar (Git Bash, nesta pasta):** `bash rodar_v25.sh`. Se o Python não for `python`, use `PY=py bash rodar_v25.sh`.

**Tempo estimado:** cerca de 20 s por variante, ou uns 3 minutos para as 7. Medi isso na VM do Claude, na pasta do seu PC.

**Verificação já feita (só do código):** rodei apenas a reprodução da v23 (`resultados/_verificacao_codigo_v23`). Ela deu os mesmos 31 detectados, 14 específicos e 17 alarmes em 11 de 66 ciclos.
As variantes novas **não** foram rodadas: ficam para você.

**Primeiro confira** `resultados/v23_reproducao`. Ela precisa repetir a v23: 31 detectados de 40 não equivalentes, 14 específicos e 17 alarmes em 11 de 66 ciclos.
Se não repetir, pare e me avise.

**Decisão que é sua:** qual variante entra no artigo. A candidata é `p40_condicional_inativos_1s`. Os dois ajustes vêm do próprio código:
- **P40 condicional:** os 9 alarmes φ8@P40 do original são todos entradas em P40 com falha, com os códigos 20, 21 e 50. Nesse caso o programa aborta e espera a pressão cair, sem temporizador.
  O verificador de conformidade já trata P40 assim (`analisa_conformidade.py`, "abortando (espera a pressão cair)").
- **Passos desabilitados:** os 5 alarmes φ10 do original vêm de um passo com ATIVO = 0 (P30 ou P100) atravessado em 10 ms.
  O limite de 1 s é o `ATRASO_PUBLICACAO_S` do modelo (TMR_DV_PASSO_DELAY): o PC não vê passos mais curtos que isso.
- **Não corrigido:** os 3 alarmes de φ9, com o trecho P20 a P110 entre 72,0 e 73,5 s contra um limite de 72,0 a 73,2 s. Saem nos mesmos ciclos com aborto e ficam visíveis na tabela.

**Saídas:**
- `resultados/<variante>/`: o resumo, os detalhes por mutante e os falsos alarmes do original.
- `comparacao_variantes.md`: a tabela que vai para o artigo.

Nada é gravado em `injecao_falhas_v23` nem em `03_Codigo`.
