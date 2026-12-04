# Injeção de falhas na tradução do programa do CLP — v23

Resposta ao item C1 do parecer. Pergunta: o monitor online detecta falhas injetadas na lógica do CLP **sem usar o rótulo do controlador** (o código de falha que o próprio CLP publica) e **sem o oráculo do modelo** (`analisa_conformidade.py` não é usado)? Tudo rodou neste computador, em contêineres sem rede; a tradução do fabricante e os dados não saíram da máquina.

## Totais

- Mutantes: **50** (A relacional/faixa 11, B preset de temporizador 14, C destino trocado 9, D supressão de falha 5, E condição removida 11).
- Equivalentes (sequência de trocas de passo `(t, de, para)` idêntica à do original nos 6 scripts): **10** (A04, A05, A06, A08, A09, C06, D03, D04, D05, E10).
- Não equivalentes: **40**.
- Detectados pelo monitor (configuração principal, observação perfeita, receita da rodada): **31 de 40** não equivalentes (78 %). Por condição que acusou primeiro: φ10 8, φ8 22, φ9 1.
  - **Específicos** (o par condição/passo da detecção nunca aparece como alarme no original): **14** — φ10 7, φ8 7; os outros 17 foram acusados por um padrão que o original também produz como falso alarme (em outro ciclo), ver abaixo.
  - Atraso até a detecção (da primeira troca de passo divergente ao ⊥): mediana 2.5 s, mín. 0.0 s, máx. 126.3 s.
- Sensibilidade: vendo só os passos publicados ao PC (≥ 1 s): **33** detectados; com a receita 13 (Recipe A) pura: **31**.
- Não detectados e não equivalentes: **9** (A03, A07, B04, B11, C05, D02, E02, E07, E09); razões na tabela.
- Falsos alarmes no ORIGINAL (6 scripts, 315 trocas de passo, 66 ciclos): **17** alarmes em 11 ciclos na configuração principal — φ8 em P40: 9; φ9: 3; φ10 em P30: 3; φ10 em P100: 2. Publicada: 22 (φ8 em P40: 9; φ10 em P15: 5; φ10 em P20: 4; φ9: 3; φ10 em P110: 1). Recipe A pura: 11 (φ8 em P40: 9; φ9: 1; φ10 em P70: 1).
- Linha de base de limiares fixos (só faixa de valor e perda, sem tempo nem sequência): **não teria como detectar nenhum mutante com os dados que a execução produz**. As linhas CF não trazem nenhum valor medido; só trazem passo, código de falha, MAQUINA_OK e o rótulo do estímulo `SENS passo:0|1|2` (valor dentro, abaixo ou acima da faixa), que é entrada escolhida pelo driver, não saída do programa. Mesmo com os valores, um limiar fixo sobre o valor acusaria igualmente o original e o mutante, porque o estímulo é o mesmo; o que o mutante muda é a decisão do programa (passo seguinte, tempo), e isso só é visível com tempo e sequência.

### Por operador

| Operador | Mutantes | Equivalentes | Detectados | Específicos |
|---|---:|---:|---:|---:|
| A relacional / faixa | 11 | 5 | 4 | 0 |
| B preset de temporizador | 14 | 0 | 12 | 6 |
| C destino trocado | 9 | 1 | 7 | 7 |
| D supressão de falha | 5 | 3 | 1 | 0 |
| E condição removida | 11 | 1 | 7 | 1 |

## Por mutante

| Id | Operador | Rede | Descrição | Equiv. | Detectado | Condição (passo) | Atraso s | Específico | Publicada | Recipe A | Razão (não detectado) | Linha de base |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| A01 | A | PASSO 020 | troca MIN/MAX na faixa de P20 (CHECK_LIMITE) | não | sim | φ8 (P40) | 7.5 | não | φ8 | φ8 |  | não (CF sem valores) |
| A02 | A | PASSO 050 | troca MIN/MAX na faixa de P50 | não | sim | φ8 (P40) | 51.69 | não | φ8 | φ8 |  | não (CF sem valores) |
| A03 | A | PASSO 080 | troca MIN/MAX na faixa de P80 | não | não |  |  |  | não | não | faixa de P80 invertida: P80 passa a sair por faixa alta (falha 81) para P100; 80→100 é aresta de desvio legal e P100 não estoura o prazo | não (CF sem valores) |
| A04 | A | PASSO 090 | troca MIN/MAX na faixa de P90 | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| A05 | A | PASSO 085 | P85: TRV1 >= MAX(P80) por TRV1 > MAX(P80) | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| A06 | A | PASSO 040 | P40: TPR1 <= 0,2 por TPR1 < 0,2 (as 2 ocorrencias) | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| A07 | A | PASSO 000 | P0: CABECOTE <= 15 por < 15 (emergencia) | não | não |  |  |  | não | não | na emergência com o passo = 15 o programa deixa de ir a P0; muda só o tempo de permanência em passos sem prazo (P15/P10), nenhuma aresta nova | não (CF sem valores) |
| A08 | A | PASSO 120 | P120: FALHA >= 20 por > 20 (retorno ao 15) | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| A09 | A | FB_FUNC_IN_RANGE | IN_RANGE: valor < minimo por <= minimo | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| A10 | A | FB_FUNC_IN_RANGE | IN_RANGE: valor > maximo por >= maximo | não | sim | φ8 (P40) | 2.49 | não | φ8 | φ8 |  | não (CF sem valores) |
| A11 | A | PASSO 030 | troca MIN/MAX na faixa de P30 (MAX de P20 x TESTE_PRESSAO) | não | sim | φ8 (P40) | 2.49 | não | φ8 | φ8 |  | não (CF sem valores) |
| B01 | B | PASSO 020 | preset do TON de P20 x0,5 (10000 ms fixo) | não | sim | φ8 (P40) | 26.56 | não | φ10 | φ8 |  | não (CF sem valores) |
| B02 | B | PASSO 020 | preset do TON de P20 x2 (10000 ms fixo) | não | sim | φ8 (P20) | 3.49 | sim | φ8 | φ8 |  | não (CF sem valores) |
| B03 | B | PASSO 020 | preset do TON de P20 x10 (10000 ms fixo) | não | sim | φ8 (P20) | 3.49 | sim | φ8 | φ8 |  | não (CF sem valores) |
| B04 | B | PASSO 030 | preset do TON de P30 x0,5 (TEMPO da receita) | não | não |  |  |  | φ10 | não | P30 fica mais curto (×0,5); φ8 só limita a duração por cima, e não há aresta nova | não (CF sem valores) |
| B05 | B | PASSO 030 | preset do TON de P30 x2 (TEMPO da receita) | não | sim | φ8 (P30) | 1.99 | sim | φ8 | φ8 |  | não (CF sem valores) |
| B06 | B | PASSO 030 | preset do TON de P30 x10 (TEMPO da receita) | não | sim | φ8 (P30) | 1.49 | sim | φ8 | φ8 |  | não (CF sem valores) |
| B07 | B | PASSO 040 | preset do TON de P40 x0,5 (5000 ms fixo) | não | sim | φ8 (P40) | 35.43 | não | φ8 | φ8 |  | não (CF sem valores) |
| B08 | B | PASSO 040 | preset do TON de P40 x2 (5000 ms fixo) | não | sim | φ8 (P40) | 2.49 | não | φ8 | φ8 |  | não (CF sem valores) |
| B09 | B | PASSO 040 | preset do TON de P40 x10 (5000 ms fixo) | não | sim | φ8 (P40) | 2.49 | não | φ8 | φ8 |  | não (CF sem valores) |
| B10 | B | PASSO 060 | preset do TON de P60 x10 (TEMPO da receita) | não | sim | φ8 (P60) | 1.99 | sim | φ8 | φ8 |  | não (CF sem valores) |
| B11 | B | PASSO 080 | preset do TON de P80 x0,5 (TEMPO da receita) | não | não |  |  |  | não | não | timeout de P80 pela metade: falha 83 mais cedo, 80→100 é aresta de desvio legal e a duração fica abaixo do prazo | não (CF sem valores) |
| B12 | B | PASSO 110 | preset do TON de P110 x10 (2000 ms fixo) | não | sim | φ8 (P110) | 1.49 | sim | φ10 | φ10 |  | não (CF sem valores) |
| B13 | B | PASSO 120 | preset do TON de P120 x10 (5000 ms fixo) | não | sim | φ10 (P100) | 126.35 | não | φ10 | φ8 |  | não (CF sem valores) |
| B14 | B | PASSO 130 | preset do TON de P130 x0,5 (15000 ms fixo) | não | sim | φ8 (P40) | 72.09 | não | φ10 | φ8 |  | não (CF sem valores) |
| C01 | C | PASSO 030 | P30 aprovado vai a 50 (em vez de 40) | não | sim | φ10 (P50) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C02 | C | PASSO 020 | P20 aprovado vai a 105 (passo nunca ativado, em vez de 30) | não | sim | φ10 (P105) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C03 | C | PASSO 050 | P50 aprovado vai a 70 (em vez de 60) | não | sim | φ10 (P70) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C04 | C | PASSO 060 | P60 aprovado vai a 72 (em vez de 70) | não | sim | φ10 (P72) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C05 | C | PASSO 085 | P85 aprovado vai a 100 (em vez de 90) | não | não |  |  |  | não | não | 85→100 é aresta legal do grafo (desvio de falha de P85); sem estouro de prazo. O ciclo fica com desvio sem código de falha, o que o monitor só classifica (“inconsistente”) e não conta como violação | não (CF sem valores) |
| C06 | C | PASSO 090 | P90 reprovado (baixo) vai a 110 (em vez de 100) | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| C07 | C | PASSO 110 | P110 vai a 130 (em vez de 120) | não | sim | φ10 (P130) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C08 | C | PASSO 135 | P135 vai a 15 (em vez de 10) | não | sim | φ10 (P15) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| C09 | C | PASSO 100 | P100 fim do timer vai a 120 (em vez de 110) | não | sim | φ10 (P120) | 0.0 | sim | φ10 | φ10 |  | não (CF sem valores) |
| D01 | D | PASSO 020 | suprime FALHAS.A0_PROCESSO = 20 (P20 faixa baixa), a transicao fica | não | sim | φ8 (P40) | 112.24 | não | φ10 | φ8 |  | não (CF sem valores) |
| D02 | D | PASSO 030 | suprime FALHAS.A0_PROCESSO = 30 (P30 faixa baixa), a transicao fica | não | não |  |  |  | não | não | sem o código 30, P40 segue o ramo nominal (40→42→50) em vez do aborto; a sequência resultante é nominal e legal | não (CF sem valores) |
| D03 | D | PASSO 050 | suprime FALHAS.A0_PROCESSO = 51 (P50 faixa alta), a transicao fica | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| D04 | D | PASSO 080 | suprime FALHAS.A0_PROCESSO = 83 (P80 tempo excedido), a transicao fica | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| D05 | D | PASSO 090 | suprime FALHAS.A0_PROCESSO = 91 (P90 faixa alta), a transicao fica | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| E01 | E | PASSO 020 | P20: timer sempre concluido (sai sem esperar 10 s) | não | sim | φ8 (P40) | 11.51 | não | φ10 | φ10 |  | não (CF sem valores) |
| E02 | E | PASSO 030 | P30: timer sempre concluido | não | não |  |  |  | φ10 | não | P30 sai sem esperar o timer (mais curto); φ8 só limita por cima | não (CF sem valores) |
| E03 | E | PASSO 050 | P50: saida aprovada sempre falsa | não | sim | φ8 (P50) | 1.99 | sim | φ8 | φ8 |  | não (CF sem valores) |
| E04 | E | PASSO 110 | P110: timer sempre concluido | não | sim | φ8 (P40) | 29.06 | não | φ10 | φ8 |  | não (CF sem valores) |
| E05 | E | PASSO 135 | P135: saida sempre falsa (trava na limpeza) | não | sim | φ8 (P40) | 69.0 | não | φ10 | φ8 |  | não (CF sem valores) |
| E06 | E | PASSO 042 | P42: liberacao automatica (circuito unico) sempre falsa | não | sim | φ9 | 55.49 | não | φ9 | φ9 |  | não (CF sem valores) |
| E07 | E | PASSO 072 | P72: atraso de 10 s removido (avanca no 1o ciclo) | não | não |  |  |  | não | não | P72 avança sem os 10 s (mais curto); φ8 só limita por cima | não (CF sem valores) |
| E08 | E | PASSO 015 | P15: avanca sem o BIC1 (confirmacao sempre verdadeira) | não | sim | φ8 (P40) | 9.4 | não | φ10 | φ8 |  | não (CF sem valores) |
| E09 | E | PASSO 080 | P80: vazao parada (StStopped) sempre falsa no ramo aprovado | não | não |  |  |  | não | não | P80 deixa de sair por vazão parada e só sai por timeout (falha 83) para P100: aresta de desvio legal, dentro do prazo T×1,2+1 s | não (CF sem valores) |
| E10 | E | PASSO 060 | P60: faixa sempre OK (InRange sempre verdadeiro) | sim | — |  |  |  | — | — |  | não (CF sem valores) |
| E11 | E | PASSO 040 | P40: timer nunca conclui (trava na despressurizacao) | não | sim | φ8 (P40) | 2.49 | não | φ8 | φ8 |  | não (CF sem valores) |

## Falsos alarmes no original (configuração principal)

| Script | Ciclo | Condição | Passo | t (s) | Detalhe |
|---|---:|---|---|---:|---|
| cob_001 | 2 | φ8 | 40 | 619.51 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| cob_001 | 2 | φ9 |  | 675.51 | P20 -> P110 levou/leva 73.5 s (limite 73.2 s) |
| cob_002 | 1 | φ8 | 40 | 154.61 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| cob_002 | 1 | φ9 |  | 209.11 | P20 -> P110 levou/leva 72.0 s (limite 72.0 s) |
| cob_002 | 3 | φ8 | 40 | 782.7 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| cob_002 | 3 | φ9 |  | 841.2 | P20 -> P110 levou/leva 72.1 s (limite 72.0 s) |
| conf_001 | 2 | φ10 | 30 | 47.23 | transicao 20 -> 30 nao existe no CLP |
| conf_001 | 2 | φ8 | 40 | 63.77 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| conf_001 | 4 | φ10 | 100 | 161.23 | transicao 40 -> 100 nao existe no CLP |
| conf_001 | 7 | φ10 | 30 | 232.64 | transicao 20 -> 30 nao existe no CLP |
| conf_001 | 16 | φ8 | 40 | 433.11 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| conf_001 | 16 | φ10 | 100 | 433.67 | transicao 40 -> 100 nao existe no CLP |
| conf_001 | 19 | φ10 | 30 | 564.29 | transicao 20 -> 30 nao existe no CLP |
| conf_001 | 19 | φ8 | 40 | 580.15 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| conf_002 | 7 | φ8 | 40 | 124.77 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| conf_003 | 4 | φ8 | 40 | 272.8 | P40 esta/ficou 7.5 s (limite 7.0 s) |
| conf_003 | 5 | φ8 | 40 | 360.82 | P40 esta/ficou 7.5 s (limite 7.0 s) |

Leitura: φ8 em P40 = aborto (falha ≠ 0) esperando a pressão cair abaixo de 0,2 bar; o prazo do monitor é o do timer fixo (5 s × 1,2 + 1 s = 7 s), mas o programa só sai quando a pressão cai, e o driver mantém o sensor no meio da faixa de P40 (0,25). φ10 com um passo desabilitado = o programa passa 1 ciclo de scan (10 ms) pelo passo desabilitado; na observação publicada (≥ 1 s) isso some. φ9 = trecho P20→P110 no limite analítico.

## Método

- **Mutantes**: `ferramentas/gera_mutantes.py` sobre uma cópia de `blocks.c` (o original não foi alterado; SHA-256 no manifesto). Restritos às redes `PASSO nnn` de `FC_CABECOTE_SEQUENCIA_A0` (cabeçote dianteiro) e ao `FB_FUNC_IN_RANGE` (comparador de faixa chamado por essas redes; A09, A10). Manifesto com diff: `mutantes/manifesto.md` e `mutantes/manifesto.csv`; cada mutante em `mutantes/<id>/blocks.c` e `mutante.diff`.
- **Execução**: o mesmo driver do teste de conformidade, sem alteração (`03_Codigo/rv_monitor/conformidade`: `main_conf.c`, `rand_driver.inc`, `rodar_conformidade.sh`, mesmas flags de gcc), um contêiner `esbmc-gcc:24.04` (= `08_Ambiente/run/Dockerfile.gcc`) por variante, `--network none`, 8 variantes em paralelo, `W=1 K=0 PAT='*'`.
- **Sementes/scripts (iguais para todos)**: `cob_001`, `cob_002`, `cob_003` (perfil cobertura, sementes 1–3, 900 s simulados cada) e `conf_001`, `conf_002`, `conf_003` (perfil caos, sementes 1–3, 600 s simulados cada) — 4.500 s simulados por variante. O plano era 10 scripts (…_005); com 8 contêineres em paralelo cada simulação ficou ≈2,5× mais lenta e o total passaria de 7 h, então o conjunto foi reduzido a 6 **antes** de qualquer mutante completar (os 4 scripts tirados estão em `_trabalho/scripts_fora_do_conjunto/`).
- **Reprodutibilidade do original**: os 6 logs do original são **idênticos byte a byte** aos logs do teste de conformidade v20 (`03_Codigo/programa_clp_em_C_fabricante/validacao_v20/conformidade_logs`). Nenhum número antigo mudou.
- **Monitor**: `ferramentas/analisa_injecao.py` importa `online_monitor.MonitorOnline` do projeto sem alteração (o código congelado não foi tocado; nem `__pycache__` foi gravado). As condições são as funções verificadas do núcleo: φ8 = `guarda.check_phi8_guardado` → `monitor_core.check_phi4_duracao_fases`; φ10 = `monitor_core.check_transicoes_validas`; φ9 = `guarda.check_phi9_guardado`. Eventos: passo inicial e uma mudança de passo por linha `CF,TR` (mais `CF,FL`); tick de 0,5 s até o fim da rodada.
- **Parâmetros**: estrutura da receita Recipe A (`config_receita13.json`, frontal), com ATIVO e TEMPO de cada passo tirados da receita efetiva da rodada (linhas `CF,REC` do original, iguais para todos os mutantes), como no teste de conformidade; P20 = 10 s (TON fixo do programa). Margem φ8 = 1,2 × tempo + 1 s; φ9 = limite analítico `plc_model.t_ciclo_max_analitico`. Sensibilidade: `publicada` (só passos ≥ 1 s, o que o PC veria) e `recipe_a` (receita 13 sem ajuste).
- **Equivalente**: sequência `(t, de, para)` das linhas `CF,TR` idêntica à do original nos 6 scripts.
- **Detectado**: em algum ciclo k o mutante tem uma violação (condição, passo) que o ciclo k do original, com o mesmo script, não tem. **Atraso**: do instante em que a primeira troca de passo diverge (a primeira das duas trocas que deixam de coincidir) até o ⊥. **Específico**: o par (condição, passo) nunca aparece como alarme no original.
- **Tempo total**: ≈ 3 h 50 min em duas etapas (21/11 ≈ 16:05–18:56 UTC, interrompida pela suspensão do computador; 22/11 10:10–11:22 UTC, refazendo os 25 pendentes/invalidados) de parede para o original (1.899 s, rodado sozinho com 10 scripts, dos quais valem os 6 do conjunto) e os 50 mutantes; por mutante 5–55 min (soma 27.2 h de contêiner).

- **Interrupção e reaproveitamento**: o computador foi suspenso em 21/11 às ≈18:56 UTC; os 25 mutantes completos antes disso (A01–B14) e o original foram reaproveitados; os 11 que estavam em execução ou foram lançados ao acordar (C01–C09, D01, D02) foram descartados (`logs/_invalidos_queda_20261121/`) e, com os demais pendentes, refeitos do zero em 22/11. Ver `ESTADO_RETOMADA.md`. A simulação é determinística (tempo simulado), então o resultado não depende de quando rodou.

## Comandos exatos

```bash
# a partir de Seminario/Entrega_v20/04_Resultados/injecao_falhas_v23 (Git Bash, Docker Desktop)
python -I ferramentas/gera_mutantes.py ../../03_Codigo/programa_clp_em_C_fabricante/plc_pc25a01_sim/sim/blocks.c mutantes
# _trabalho/pkg/<id>/sim = copia de plc_pc25a01_sim/sim com mutantes/<id>/blocks.c; _trabalho/conf = main_conf.c, rand_driver.inc, rodar_conformidade.sh + scripts/ (6)
bash ferramentas/rodar_mutantes.sh 8 ORIG A01 ... E11     # cada variante:
#   docker run --rm --network none --memory 1g -e W=1 -e K=0 -e PAT='*' -v <pkg/id>:/pkg:ro -v <conf>:/conf:ro -v <logs/id>:/out esbmc-gcc:24.04 bash /conf/rodar_conformidade.sh
python -I -X utf8 ferramentas/analisa_injecao.py
python -I -X utf8 ferramentas/gera_resumo.py
```

## Arquivos

- `resultado_por_mutante.csv` (uma linha por mutante), `csv/<id>.csv` (por mutante × script × configuração), `falsos_alarmes_original.csv`, `logs/<id>/*.csv` (linhas CF), `logs/_tempos.csv`, `mutantes/manifesto.*`, `ferramentas/`.
