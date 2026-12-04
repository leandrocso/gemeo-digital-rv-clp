# Fase 2 — Núcleo em C + ESBMC (versão final, receita Recipe A)

Ambiente: ESBMC **8.5.0** (64-bit, build Windows), solver **Z3 v4.13.3**, já instalado
localmente (binário pré-compilado, sem necessidade de baixar). **Não há compilador C
tradicional disponível** neste ambiente (sem `gcc`/`clang`/WSL) — o próprio ESBMC serve de
executor do teste diferencial (item 1), já que os dados usados lá são 100% **concretos** (sem
`nondet_*`): o ESBMC symbolic-executa o caminho concreto e os `assert()` de equivalência
funcionam como oráculo de teste, exatamente como um `assert()` rodaria num binário compilado
normalmente.

Todos os resultados abaixo são de execuções reais (`rodar_verificacao.sh` /
`resultado_verificacao.txt`), não estimados.

## 1) Diferencial: C reproduz o Python contra dado real

1.200 casos amostrados dos ~19.000 ciclos reais da receita 13 "Recipe A" (ver `gerar_amostra.py`),
cobrindo as **quatro** funções do núcleo de fato avaliadas contra dado real em
`validar_dados_reais.py`, **mais 300 traces de passos** para a φ6 online (item abaixo):

| Função | Casos reais amostrados | Cobertura |
|---|---|---|
| `check_janela_na_fase` (φ1, φ3, `janela_P20`, `janela_P90`) | 467 | OK, violação de MIN, violação de MAX **exatamente na fronteira** (o caso que motivou a correção de fronteira), violação de MAX acima |
| `check_perda_maxima` (`perda_P30`, `perda_P60`) | 303 | perda abaixo do TARGET, **exatamente igual ao TARGET** (fronteira fechada: não viola) e acima do TARGET |
| `check_falha_nao_reportada` (φ2) | 41 (todas as combinações `ID_FALHA`×processo observadas) | — |
| `check_phi5_duracao_ciclo` (φ5) | 389 | `TEMPOTESTE` abaixo e acima do `T_ciclo_max` calibrado |
| `check_transicoes_validas` (φ6 **online**) | 300 **traces gerados** (112 válidos, 188 violados) sobre o grafo do CLP de frontal e traseira | caminhadas válidas (nominal e aborto) e mutantes (estado trocado, início errado, sequência aleatória). **Não são ciclos do banco** — o banco não tem a sequência de passos — e o oráculo é o Python validado |

`check_phi4_duracao_fases` e `check_phi6_sequencia_ativa` **não entram no diferencial** —
`tab_resultados` não grava timestamp por fase, então não existe "resultado real esperado" para
comparar (limitação documentada e aceita, não pendência — ver README). São verificadas só
simbolicamente (item 2).

**Resultado: `VERIFICATION SUCCESSFUL` — 123 de 123 propriedades passaram, 0 divergências entre
C e Python nos 1.500 casos × 4 campos (`violado`, `indice_fase`, `valor_observado`, `limite`) =
6.000 comparações.** (Tempo: 1.201 s, com `--nan-check` — as 300 traces de passos têm laços aninhados de 32 arestas.)

## 2) Verificação simbólica com ESBMC (φ1–φ6 + perda_P30/P60 + φ6 online, φ4 em duas provas)

Cada harness usa `nondet_int()`/`nondet_double()` + `__ESBMC_assume()` com faixas informadas
pelo dado real (quando existe — φ1/φ2/φ3/φ5) ou pela config sintética (φ4, que só é validável em
cenário sintético — ver limitação aceita). `assert()` cobre tanto invariantes de implementação
(índice de fase dentro dos limites do array — checado automaticamente pelo `--overflow-check` do
ESBMC junto com overflow aritmético) quanto **corretude funcional simbólica** (ex.: "se a função
diz não-violado, o valor está mesmo dentro da janela, para *qualquer* valor na faixa assumida" —
não só para os casos concretos do diferencial).

> Não há nenhuma operação de **divisão** em `monitor_core.c` — a classe "divisão por zero" não
> se aplica a este núcleo; documentado aqui em vez de simular uma prova vazia.

| Propriedade | Harness | Unwind | Resultado ESBMC | Propriedades verificadas | Tempo |
|---|---|---|---|---|---|
| **φ1** (P80, Carga) | `harness_janela.c` | 10 | ✅ VERIFICATION SUCCESSFUL | 35 | 94 s |
| **φ2** (nivelamento) | `harness_phi2.c` | 5 | ✅ VERIFICATION SUCCESSFUL | 7 | 2 s |
| **φ3** (P50, Vácuo) | *(mesma prova de φ1 — mesma função)* | 10 | ✅ VERIFICATION SUCCESSFUL | 35 | 94 s |
| **`perda_P30` / `perda_P60`** (teste de pressão / vácuo) | `harness_perda.c` | 10 | ✅ VERIFICATION SUCCESSFUL | 36 | 12 s |
| **φ4a** (duração por fase — segurança + soundness) | `harness_phi4_soundness.c` | 27 | ✅ VERIFICATION SUCCESSFUL | 46 | 2.067 s |
| **φ4b** (duração por fase — completude) | `harness_phi4_completude.c` | 27 | ✅ VERIFICATION SUCCESSFUL | 42 | 192 s |
| **φ5** (duração do ciclo) | `harness_phi5.c` | 10 | ✅ VERIFICATION SUCCESSFUL | 64 | 30 s |
| **φ6** (sequência ativa) | `harness_phi6.c` | 15 | ✅ VERIFICATION SUCCESSFUL | 34 | 37 s |
| `janela_P20`/`janela_P90` (informativas) | *(mesma prova de φ1/φ3)* | 10 | ✅ VERIFICATION SUCCESSFUL | — | — |
| **φ6 online** (relação de transição) | `harness_transicoes.c` | 14 | ✅ VERIFICATION SUCCESSFUL | 71 | 45 s |
| **NaN / ∞ = violação** (janela, perda, φ4, φ5) | `harness_naofinito.c` | 6 | ✅ VERIFICATION SUCCESSFUL | 55 | 2 s |
| **Diferencial** (1.200 casos reais + 300 traces de passos) | `diferencial.c` | 470 | ✅ VERIFICATION SUCCESSFUL | 123 | 1.201 s |

**Total: 10 execuções de ESBMC, 390 propriedades simbólicas verificadas + 123 do diferencial
(6.000 comparações concretas), 0 falhas, ~3.680 s (≈ 1 h) de tempo total de verificação.**
Opções: `--overflow-check --nan-check --multi-property` em todas, **exceto φ4 (4a/4b), sem `--nan-check`**. A suíte foi
rodada em duas partes com a mesma configuração (passos 1–3 e 4a–8; log completo em `resultado_verificacao.txt`).
(Os tempos variam com a carga da máquina. φ4 ficou mais cara porque o espaço de estados é agora
**simbólico** — `num_estados` ∈ [1, 24] — para cobrir também os 22 passos do CLP.)

### Por que φ4 foi dividida em duas provas

A versão original do harness de φ4 juntava soundness e completude num só arquivo, com os asserts de
completude em laço sobre as `MAX_N=8` posições do trace. Isso desdobra 8 vezes uma subtração de
`double` com indexação simbólica `t_max_por_fase[s]` e **não terminou em 43 min** (antes do
reforço da completude: 111 s). A solução foi dividir em duas provas que, juntas, cobrem o mesmo
conjunto de propriedades:

- **φ4a — segurança + soundness** (`harness_phi4_soundness.c`): `states[i]` totalmente livre
  (nunca indexa `t_max_por_fase` fora dos limites), índice reportado válido, "violado" implica
  duração realmente acima do limite, `valor_observado` é a duração real.
- **φ4b — completude** (`harness_phi4_completude.c`): ausência de falso negativo — todo registro
  anterior ao reportado (ou o trace inteiro, se "OK") está realmente conforme. Em vez de repetir o
  assert nas 8 posições, usa **um índice `k` não-determinístico** em `[0, MAX_N)`; provar para um `k`
  arbitrário equivale a provar para todos (não é amostragem).
- **Sanidade da completude:** um mutante de `monitor_core.c` que devolve sempre "OK" para `n > 0`
  foi **reprovado** por φ4b (assert de `harness_phi4_completude.c` violado) — a prova não é vazia.
  Um segundo mutante (limite deslocado `dur > limite + 1000.0`) não foi concluído em 420 s,
  portanto não é evidência.
- **Sanidade da `perda`:** dois mutantes de `check_perda_maxima` foram **reprovados** por
  `harness_perda.c` — `v >= limite` (fronteira aberta em vez de fechada: o assert "v == limite não
  viola" falha) e `v > limite + 1.0` (limite deslocado).

**φ6 online e φ4 generalizada (v7).** `check_transicoes_validas` (relação de transição do grafo do CLP,
`plc_model.py`) e `check_phi4_duracao_fases` com o parâmetro `num_estados` (22 passos do CLP em vez das
13 fases da receita) entraram no núcleo C. `harness_transicoes.c` prova, para qualquer trace de até 6
passos e qualquer grafo de até 6 arestas: **soundness** (violação implica um par realmente fora do grafo
ou um início errado, com os campos corretos), **completude** ("OK" implica todo par no grafo) e que a
violação reportada é a **primeira**. φ4 passa a ser provada para `num_estados` simbólico.
- **NaN e infinito = violação (v8).** Antes, NaN passava por todas as comparações do núcleo e era aceito como "sem
  violação" (janela, perda, φ4, φ5). Agora `nao_finito(x)` (`x != x || x > DBL_MAX || x < -DBL_MAX`) é testado na
  entrada dessas funções, e dado ou limite não finito é **violação**. `harness_naofinito.c` deixa o dado como `double`
  **sem faixa** (premissa: ser não finito, expressa com um predicado independente da função sob prova) e prova que cada
  função o reprova (55 propriedades). Três mutantes foram reprovados — um deles (`nao_finito` sem detectar NaN) passou
  **vazio** na primeira versão do harness, que usava a própria função nas premissas; achado e corrigido.
  Por que φ4 roda sem `--nan-check`: com ele a prova (4a) não terminou em 35 min; é dispensável porque o núcleo rejeita
  `t_in`/`t_out`/limite não finitos antes da subtração, e `harness_naofinito.c` (com `--nan-check`) prova a guarda.
- **Sanidade da φ6 online:** dois mutantes de `check_transicoes_validas` foram **reprovados** — conferir só
  os 3 primeiros pares (1 propriedade falhou) e ignorar o passo inicial (2 falharam).

`perda_P30` e `perda_P60` também compartilham **uma** função (`check_perda_maxima`), provada em
`harness_perda.c` com soundness (violado ⇔ `v > limite`, fronteira fechada) e completude
(primeira ocorrência da fase / "fase ausente" só se ela realmente não ocorre).

φ1 e φ3 (e as janelas informativas `janela_P20`/`janela_P90`) usam **literalmente a mesma
função** do núcleo (`check_janela_na_fase`, ver `monitor.py`) — uma única prova simbólica cobre
as quatro por construção; não há necessidade de reprovar a mesma lógica quatro vezes.

> Comandos exatos, opções (solver, *unwinding assertions*, estouro, ponto flutuante), tratamento de NaN/∞, faixas assumidas por harness e tamanho do núcleo: ver o README, seção "Reprodutibilidade da verificação".

### Por que unwind varia entre harnesses

O `--unwind` precisa ser maior que o maior laço `for`/`while` de cada harness+função. os harnesses de φ4
precisaram de 27 (24 estados + folga) porque itera as `NUM_PHASES=13` posições do vetor `t_max_por_fase` além do laço de
inicialização do trace (`MAX_N=8`); os demais bastou cobrir `MAX_N` (8 ou 12) com folga. Nenhuma
execução emitiu aviso de "unwinding assertion" com o valor final usado — bound suficiente
confirmado, não estimado.

## 3) Limitações documentadas no código C (não são TODO)

Replicadas de `monitor_core.py`/README, agora também como comentário formal em
`monitor_core.h`/`.c` e nos harnesses correspondentes — para constarem tal como aparecerão na
Seção VI (Discussão) do artigo:

1. **φ4 (duração por fase) não é validável contra dado real.** `tab_resultados` só grava o
   `TEMPOTESTE` agregado do ciclo, não a duração de cada fase individualmente — nenhuma tabela do
   banco (incluindo `tab_falhas_registro`) preserva esse dado. φ4 é verificada aqui **apenas**
   simbolicamente, com faixas informadas pela configuração sintética.
2. **(RESOLVIDA na v6) P60 não tinha janela formal.** Pelo código do CLP do fabricante, o `TARGET`
   de P30/P60 é a **perda máxima** tolerada — agora coberto por `check_perda_maxima`
   (`perda_P30`/`perda_P60`), com prova ESBMC e diferencial. Era a maior lacuna de escopo (43 de
   45 falhas fora de escopo).
3. **Paradas do operador ("PROCESSO INTERROMPIDO", 368 ciclos) não têm detecção própria.** No
   CLP o final `2` do código é o operador apertando `BPC1` — categoria `INTERROMPIDO_OPERADOR`, fora
   de TP/FN. Investigamos estender φ6 para detectar isso a partir de `VALORES` e **rejeitamos** a
   aproximação por regressão (142–145 falsos positivos novos em ciclos saudáveis reais — ver
   `validar_dados_reais.py` e README). φ6 continua limitada ao cenário sintético.

## Arquivos

```
c/
├── monitor_core.h / .c     # nucleo em C, porte de monitor_core.py (fronteira MAX aberta)
├── gerar_amostra.py        # exporta amostra real (receita 13) -> amostra_*.h
├── amostra_janela.h        # 467 casos reais (gerado, nao editar a mao)
├── amostra_perda.h         # 303 casos reais (gerado)
├── amostra_falha.h         # 41 casos reais (gerado)
├── amostra_transicoes.h    # 300 traces de passos + grafo frontal/traseira (gerado)
├── amostra_phi5.h          # 389 casos reais (gerado)
├── diferencial.c           # roda o nucleo em C contra a amostra e compara com o Python
├── harness_janela.c        # ESBMC: phi1/phi3/janela_P20/janela_P90
├── harness_perda.c         # ESBMC: perda_P30/perda_P60 (check_perda_maxima)
├── harness_phi2.c          # ESBMC: phi2
├── harness_phi4_soundness.c   # ESBMC: phi4 seguranca + soundness (so sintetico)
├── harness_phi4_completude.c  # ESBMC: phi4 completude (indice simbolico k)
├── harness_phi5.c          # ESBMC: phi5
├── harness_phi6.c          # ESBMC: phi6 (sequencia fixa, monitor sintetico)
├── harness_transicoes.c    # ESBMC: phi6 ONLINE (check_transicoes_validas)
├── harness_naofinito.c     # ESBMC: NaN/infinito = violacao (janela, perda, phi4, phi5)
├── rodar_verificacao.sh    # roda tudo (o "Makefile" deste projeto -- make nao disponivel)
├── resultado_verificacao.txt  # saida real da ultima execucao completa
└── RELATORIO_FASE2.md      # este arquivo
```

Para reproduzir (ajustar a variável `ESBMC` no início do script se o binário estiver em outro
caminho):

```bash
cd rv_monitor/c
python gerar_amostra.py --sql "<caminho para dump_sintetico.sql>" --n 150
./rodar_verificacao.sh
```
