# Monitor de Runtime Verification — Máquina de enchimento de fluido de freio (fabricante, receita "Recipe A")

Projeto/seminário da disciplina **disciplina de pos-graduacao (omitida no suplemento anonimo)** (instituicao omitida)),
construído sobre a referência **#66** da lista de sugestões:

> Fei Tao, He Zhang, Ang Liu, Andrew Y. C. Nee. *"Digital Twin in Industry: State-of-the-Art"*.
> IEEE Transactions on Industrial Informatics, vol. 15, no. 4, pp. 2405–2415, 2019.

---

## Histórico da modelagem (leia antes de mexer no código)

| Versão | O que mudou |
|---|---|
| v1 | Arquitetura inicial com fases fictícias, só para validar o monitor. |
| v2 | Dados **reais da nossa máquina** — receita **13 "Recipe A"** (18.996 ciclos frontal+traseira, 326 revisões de parâmetro): telemetria de canal único em mbar, φ2 **redesenhada** (nivelamento sem PV gravado), limiares **dinâmicos por revisão**, sequência ativa e janelas **derivadas do campo `ATIVO`** (não hardcoded), φ5 **calibrada empiricamente**, `ANOMALIA_ROTULAGEM` isolada como categoria própria. |
| v3 | **Correção de fronteira em `check_janela_na_fase`**: confirmado em escala (518 falhas reais de "MÁXIMO ATINGIDO") que o limite superior é **aberto** (`valor < MAX`, não `≤`) — recuperou 6 dos 8 falsos negativos "dentro do escopo". Investigada (e **rejeitada**, por regressão) uma aproximação de φ6 via `VALORES` para os 2 casos restantes. |
| v4 | **Fase 2**: núcleo (`monitor_core`) portado para C e verificado com **ESBMC 8.5.0** — diferencial contra 897 casos reais (0 divergências) + prova simbólica das 6 propriedades (0 falhas). Ver [`c/RELATORIO_FASE2.md`](c/RELATORIO_FASE2.md). |
| v5 | **Foco exclusivo na Recipe A**: removidas todas as referências à receita anterior (descontinuada) do código, da configuração e da documentação. Harnesses do ESBMC reforçados com asserts de **completude** (a função não pode esconder uma violação, além de não errar quando acusa). |
| v6 | **Código do CLP do fabricante lido** (PDF de 726 págs do projeto TIA `PROJ_CLP`). Três correções: **(1)** P30 e P60 **têm janela** — o `TARGET` é a *perda máxima* tolerada e o PV gravado é a perda (`perda_P30`/`perda_P60`, `PV > TARGET` viola); **(2)** os códigos "PROCESSO INTERROMPIDO" (final 2, inclusive o 102 da φ2) são o **operador apertando `BPC1`** — categoria própria `INTERROMPIDO_OPERADOR`, fora de TP/FN; **(3)** fronteiras e semântica do PV documentadas com base no código (`FUNC_IN_RANGE` fechado). FN 47 → 1, FP inalterado. |
| v7 | **φ4 e φ6 online**, sem comunicação com o CLP: modelo do CLP (`plc_model.py`: 22 passos, grafo de transições, timers), monitor incremental (`online_monitor.py`) que reaproveita o núcleo verificado, simulador do fluxo de passos e **validação do modelo contra os 18.996 ciclos reais** (duração prevista × `TEMPOTESTE`). Nova φ6 como **relação de transição** (`check_transicoes_validas`, em C e provada no ESBMC); φ4 generalizada a `num_estados`. Correção: o CLP **não tem OPC UA** (firmware V4.2). |
| **v8 (esta)** | **NaN e infinito = violação** em todas as funções que leem valores ou timestamps (janela, perda, φ4, φ5), no C e no Python, com prova própria no ESBMC (`harness_naofinito.c`) e `--nan-check` em toda a suíte. Corrigidas incoerências do README (título, "OPC UA", contagem de cenários) e resolvido o ponto em aberto do `T_max` de STANDBY/TRANSIT. |

## Atualização dos dados — dump de 04/11/2026

O **código não mudou** (fontes inalteradas desde 14/10/2026); só os dados. As seções abaixo e o histórico citam,
em vários pontos, os números do dump de 11/09/2026 (18.996 ciclos). Os números **vigentes** são estes:

| | dump 11/09/2026 (`dump_sintetico.sql`) | dump 04/11/2026 (`dump_sintetico.sql`) |
|---|---|---|
| ciclos da receita 13 (circuitos 1 e 2) | 18.996 | **19.703** (+707, de 11 a 28/09/2026) |
| revisões de parâmetros da receita | 326 | **332** |
| TP / FN / FP / TN | 792 / 1 / 90 / 17.717 | **864 / 1 / 96 / 18.338** |
| paradas do operador / rotulagem cruzada | 368 / 28 | **376** / 28 |
| detecção (IC 95 % de Wilson) | 99,87 % [99,29; 99,98] | **99,88 %** [99,35; 99,98] |
| falsos positivos | 0,51 % [0,41; 0,62] | **0,52 %** [0,43; 0,64] |
| precisão | 89,8 % | **90,0 %** [87,9; 91,7] |
| ablação A / B / C / D (detecção) | 96,0 / 99,6 / 99,9 / 99,9 % | **95,5** / 99,6 / 99,9 / 99,9 % |
| φ9 (p99 × 1,10), dianteiro / traseiro | 288,2 s / 284,9 s | 288,2 s / 284,9 s (iguais) |
| modelo × dado (P20/P30, resíduo de 0 a 3 s) | 92 de 99 | **93 de 100** |

- Nenhum dos 18.996 ciclos anteriores mudou (0 alterados, 0 ausentes). Os 707 novos: 72 TP, 0 FN, 6 FP (todos de φ9), 621 TN
  e 8 paradas do operador. O último ciclo da receita 13 é de 28/09/2026; o dump traz outras receitas até 04/11/2026.
- Quatro ciclos têm TEMPOTESTE negativo e nenhuma violação (−1.008 s em 05/12/2025; −874, −670 e −611 s em setembro de 2026);
  φ9 só limita por cima e não os sinaliza.
- A suíte do ESBMC, a k-indução e a cobertura **não foram refeitas**: não dependem dos dados (entradas simbólicas), as faixas
  assumidas contêm as observadas também no dump novo (PV de −50 a 1.054 mbar; TEMPOTESTE de −1.008 a 3.031 s) e os casos reais
  do teste diferencial continuam iguais no dump novo.
- Reprodução: `python analise_dumps.py --novo <dump_sintetico.sql> --velho <dump_sintetico.sql>` (saída em `analise_dumps_resultado.txt`).
  Os relatórios `relatorio_validacao_real.md` e `relatorio_modelo_clp.md` foram regenerados com o dump novo; os do dump antigo
  ficaram em `*_dump20260911.md`.

## Segunda receita validada com dado real — receita B

`analise_por_receita.py` lista os ciclos por receita do banco e roda o **mesmo monitor, sem alterar nenhuma linha**, em outra receita
(`python analise_por_receita.py --sql dump_sintetico.sql --receitas 13 39`; saída em `analise_por_receita_resultado.txt`). Só mudam os dados que o
monitor já lê: limiares e fases ativas de cada revisão e o limite de φ9, recalibrado com os ciclos sem falha da receita. A receita 13 sai igual à do artigo.

| | Recipe A (13) | receita B (39) |
|---|---|---|
| ciclos (circuitos 1 e 2) / revisões | 19.703 / 332 | **32.036 / 174** (15/03/2024 a 04/11/2026) |
| TP / FN / FP / TN | 864 / 1 / 96 / 18.338 | **1.328 / 3 / 170 / 30.050** |
| paradas do operador / rotulagem cruzada | 376 / 28 | 348 / **137** |
| detecção (IC 95 %) | 99,88 % [99,35; 99,98] | **99,77 %** [99,34; 99,92] |
| falsos positivos | 0,52 % [0,43; 0,64] | **0,56 %** [0,48; 0,65] |
| precisão | 90,0 % | 88,7 % |
| φ9 dianteiro / traseiro | 288,2 s / 284,9 s | 235,4 s / 245,3 s |

Ressalvas: o rótulo continua sendo do controlador; o banco não guarda a sequência de passos, então φ8, φ10 e o grafo de transições **não** são exercidos
(o autômato não muda: a receita só liga/desliga fases pelo campo ATIVO). Os valores da receita B (PV −3 a 250 mbar; TEMPOTESTE −412 a 3.366 s) estão nas faixas
das provas do ESBMC. Nas receitas MIB (27) e MAB (25) há valores fora dessas faixas (PV ≈ 1,24 milhão de mbar; TEMPOTESTE −2.147.483.648), por isso não foram incluídas.

## Como isto se conecta ao entregável da disciplina

O entregável pedido é: **construir um gêmeo digital simples de uma planta controlada e usar
*runtime verification* (RV) para detectar divergência entre o modelo e a planta física.**

| Conceito do entregável | Onde está no código |
|---|---|
| **Gêmeo digital — entidade virtual (VE)** = modelo do autômato | [`automaton.py`](automaton.py): fases conhecidas + `build_active_sequence()` (genérico, por receita) |
| **Planta física — dados observados** = *trace* de execução | [`trace_format.py`](trace_format.py): um ciclo real/simulado de UM circuito |
| **Runtime verification** = monitor que checa propriedades formais sobre o trace | [`monitor_core.py`](monitor_core.py) (núcleo φ1–φ6 + janelas genéricas) + [`monitor.py`](monitor.py) (orquestração) |
| **Detecção de divergência modelo ↔ planta** | violação de qualquer φ1–φ6 (φ6 cobre inclusive "fase desativada apareceu") |
| **Experimento / resultados** (Seção V do artigo IEEE) | [`main.py`](main.py) (cenários sintéticos) + [`validar_dados_reais.py`](validar_dados_reais.py) (18.996 ciclos reais) |

---

## Fases ativas e janelas são POR RECEITA (derivadas do `ATIVO`, não hardcoded)

A receita **13 "Recipe A"** ativa um subconjunto próprio das fases do autômato — por exemplo, mantém
**P60 (Teste de Vácuo) ATIVO** e desativa P70/P85. Por isso a sequência ativa **não é uma lista
fixa no código**. Duas decisões de projeto:

1. **Sequência ativa por revisão** — `automaton.build_active_sequence(fases_ativas)` monta
   `STANDBY → (fases com ATIVO=1, em ordem canônica) → PROCESS_END` a partir de QUALQUER conjunto
   de fases ativas. `config.py` usa isso uma vez, ao carregar a receita corrente (monitor
   sintético); `receita_sql.sequencia_ativa_da_revisao()` faz o mesmo **por revisão**, na
   validação contra dado real (útil se uma receita mudar as fases ativas no meio do histórico).
2. **Janelas por fase ativa com MIN/MAX** — φ3 (P50) e φ1 (P80) mais as demais fases ativas que
   tiverem janela formal. A Recipe A define MIN/MAX também para **P20** e **P90** — `monitor.py` e `validar_dados_reais.py`
   agora iteram sobre `cfg.janelas` / `receita_sql.fases_com_janela(parametros)` (tamanho
   variável) em vez de duas fases fixas, produzindo resultados `janela_P20`, `janela_P90` além
   dos históricos φ1/φ3. Fases só com `TARGET` (sem `MIN`/`MAX` — `P30`, `P60` nesta receita) **não
   têm janela de valor**, mas têm um **limite de perda máxima** — o código do CLP usa o `TARGET`
   como a perda tolerada (ver a seção "O que o código do CLP esclareceu" abaixo):
   `perda_P30`/`perda_P60`, via `receita_sql.fases_com_perda_maxima()`.

Sequência ativa da receita 13 (Recipe A), igual nos dois circuitos:

```
STANDBY → TRANSIT → P20 (Pressurização) → P30 (Teste de Pressão) → P50 (Primeiro Vácuo) →
P60 (Teste de Vácuo) → P80 (Carga) → P90 (Teste Hidráulico) → P100 (Nivelamento) → PROCESS_END
```

`P70` (Segundo Vácuo) e `P85` (Carga Final) seguem desativados — se aparecerem no trace real, é
divergência estrutural (violação de φ6).

> **Lacuna conhecida (herdada):** só temos código/descrição para 13 das até-22 fases possíveis da
> máquina. **Não inventamos** as ~9 restantes.

Consequência prática mantida: a máquina tem **duas cabeças de enchimento** (frontal = processo 1,
traseira = processo 2) com limiares numéricos **diferentes** — o monitor roda por **circuito**.

---

## Mudança de telemetria: um único canal em mbar

Cada fase carrega um campo só, `valor_mbar` (`PhaseRecord`); seu significado físico (vácuo,
pressão de carga, nivelamento) depende de qual fase é o registro — a receita define MIN/ALVO/MAX
em mbar para tudo. Ver [`trace_format.py`](trace_format.py).

---

## Vocabulário mínimo de lógica temporal

- **`G φ`** (*globally*, "sempre"): `φ` vale em **todos** os instantes — **segurança**.
- **`F φ`** (*finally*, "eventualmente"): `φ` vale em **algum** instante — **vivacidade**.
- **`F≤T φ`** (*bounded eventually*): `φ` vale **dentro de `T`** — torna "a fase/o ciclo termina"
  refutável num trace finito.

---

## O que o código do CLP esclareceu (v6)

o fabricante forneceu o programa do CLP (Siemens S7-1200, projeto TIA `PROJ_CLP`, impresso em PDF).
Os blocos relevantes são `FC1/FC18/FC19` (sequência do cabeçote A0/A1/A2 = frontal/traseira/
embreagem), `FC2/FC20/FC21` (acionamentos e cálculos de runtime), `FB17 FUNC_IN_RANGE`,
`DB14 FALHAS` e `FC9 DATAVIEW`/`DB61`/`DB62` (interface PC↔CLP). O que mudou no monitor:

1. **P30 e P60 têm limite — o `TARGET` é a perda máxima.** No início do passo o CLP calcula
   `TESTE_PRESSAO = TPR1 − DESEJADO` (P30) e `TESTE_VACUO = TVC1 + DESEJADO` (P60); ao fim do timer
   `TEMPO`, reprova se a leitura saiu desse limite (códigos 30 e 61). O PV gravado nesses passos é
   **a perda**. Evidência no dado real: **0 de 17.807** ciclos sem falha têm `PV > TARGET`, e
   69 de 70 falhas de código 61 têm. É o que fechou a "maior lacuna de escopo" das versões
   anteriores (43 dos 45 FN fora de escopo eram P60). Fronteira **fechada** (`PV > TARGET`),
   como o `FUNC_IN_RANGE` do CLP.
2. **Códigos "PROCESSO INTERROMPIDO" = operador apertou parar.** O final `2` (22, 32, 42, 52, 62,
   72, 82, 87, 92, **102**, 112) é gerado pela borda de subida de `BPC1` ("BOTÃO PARADA CABEÇOTE 1")
   em cada passo. Não é violação de limite nem de tempo. São **368 dos 1.189 casos**. Passam a uma
   categoria própria (`INTERROMPIDO_OPERADOR`), fora de TP/FN — antes inflavam TP (o monitor os
   pegava só por acidente, via PVs zerados após o corte) e FN. A φ2 (código 102) é, portanto, uma
   checagem sobre o **rótulo** "operador parou no nivelamento" — não sobre um valor medido.
3. **Fronteiras.** `FUNC_IN_RANGE` é **fechado nos dois lados** (`v < min` → baixo, `v > max` →
   alto). Nosso `MAX` **aberto** (`v >= max` viola) não contradiz o CLP: ele compensa o
   arredondamento de 2 casas do PV gravado (o CLP viu 6,004, o banco guarda 6,00), o que explica
   os 16 casos com `PV == MAX` exato entre as falhas de "máximo atingido".
4. **O PV é uma amostra única no fim do timer `TEMPO`** do passo (no P80, `TEMPO` é o *timeout*
   da carga — estourá-lo gera o código 83). Falha em qualquer passo desvia para P40 → P100 → P110
   (grava dados) → P120.
5. **Para φ4/φ6 online.** O `DB62 DV_PLC_PC` publica ao PC, por circuito, `A*_PASSO`, `A*_STATUS`,
   `A*_FALHA_PROCESSO`, `PASSO_OK`, `CAPTURA` e `RESULT_PASSO_*`. **Não por OPC UA** — a CPU
   (firmware V4.2) não tem servidor OPC UA; o software do fabricante no PC os lê por **S7 (PUT/GET)**, que está
   habilitado, mas não persiste os passos. Uma fonte que registre as trocas de passo com timestamp
   permitiria avaliar φ4 e φ6 contra o equipamento real (ver "Monitor ONLINE", abaixo).
   O P40 tem limites fixos [0; 0,5] em `TPR1` (códigos 40/41), que **não** estão no banco.

---

## Monitor ONLINE de φ4 e φ6 (v7) — sem comunicação com o CLP

**O problema.** φ4 (duração por fase) e φ6 (sequência) nunca puderam ser avaliadas contra o
equipamento: o banco só guarda um timestamp por ciclo. O CLP, porém, executa uma **máquina de
estados conhecida** (código do fabricante) e **publica o passo atual ao PC**. A v7 transforma isso num
monitor que consome um **fluxo de eventos de passo** — venha ele de onde vier.

**Correção de premissa.** O CLP **não tem servidor OPC UA** (CPU 1214C **firmware V4.2**, TIA V15.1;
o Web server está desativado). O que ele tem habilitado é **PUT/GET** (S7), e é por aí que o software
do fabricante no PC já lê `DB62` (`tab_tags_plc`: `pc_PASSO_1` = `DB62.DBW56`, `pc_STATUS_1` = `DBW58`…).
Esse software lê o passo, mas **não o persiste** — só grava o resultado do ciclo. Como não há
comunicação direta com o CLP, o monitor é **independente da fonte** (interface `Evento`), e foi
exercitado contra um **simulador** do CLP.

### O que foi construído

| Arquivo | Papel |
|---|---|
| [`plc_model.py`](plc_model.py) | O CLP como modelo: 22 passos, **grafo de transições** (fluxo nominal + desvios de falha/aborto + extras da traseira), **timers** (receita e constantes `T#..` do CLP), passos que o PC pode **não observar**, atraso de publicação de 1 s |
| [`online_monitor.py`](online_monitor.py) | `MonitorOnline`: reavalia o trace parcial com as **mesmas funções verificadas** do núcleo a cada evento/`tick`; classifica o ciclo (aprovado / reprovado / **interrompido pelo operador** / inconsistente) |
| [`plc_simulator.py`](plc_simulator.py) | Gera o fluxo que o CLP publicaria (nominal, falha de limite, parada do operador, timeout, travado, trajetos ilegais), com a regra de publicação de 1 s |
| [`main_online.py`](main_online.py) | Roda o monitor contra o simulador nos dois circuitos (22 cenários cada) |
| [`validar_modelo_clp.py`](validar_modelo_clp.py) | **Valida o modelo contra os 18.996 ciclos reais** (sem CLP): duração prevista × `TEMPOTESTE` |
| `monitor_core` (`check_transicoes_validas`, `check_phi4_duracao_fases` generalizada) | Núcleo novo/generalizado, **portado para C e provado no ESBMC** |

### φ4 online e φ6 como relação de transição

- **φ4 online:** o prazo é detectado **quando estoura**, sem esperar o passo terminar — o passo aberto
  entra no núcleo com `t_out = agora`. `T_max = tempo_esperado × 1,20 + 1 s` (a margem de 20% é decisão
  nossa; o 1 s é o atraso de publicação do CLP). Passos sem prazo no CLP (0, 10, 15, 42) não têm limite.
- **φ6 como grafo** (`G(passo(i−1) → passo(i) ∈ arestas)`): aceita o fluxo nominal **e o aborto**
  (qualquer falha ou parada do operador → P40 → P100/P110 → P120), que a φ6 de sequência fixa trataria
  como violação. Rejeita o que o CLP não faz: voltar de passo, pular passo de receita ativo, entrar em
  **P105/P106/P132** (nunca ativados no programa), ou ver um passo **desativado na receita**.
- **Passos saltáveis.** P42/P72 (esperas que passam na hora) e os passos desativados na receita não
  chegam ao PC; o grafo é **fechado** sobre eles (`60 → 70(desativado) → 72 → 80` aparece como `60 → 80`).
- **Parada do operador** passa a ser **observada** (classe `interrompido_operador`), não só inferida
  por acidente como no banco.

### Resultados

**Simulador (fluxo simulado — não é a máquina):** 32/32 anomalias injetadas detectadas, **0 falsos
positivos** nos cenários legítimos (nominal, falha de limite, aborto do operador, timeout de P80),
**24/24** classificações de ciclo corretas, atraso de detecção de prazo ≤ 0,5 s (período do `tick`).
Isso verifica que o monitor **aceita os caminhos legítimos e rejeita os ilegítimos** que o modelo define;
como o simulador usa o mesmo modelo, **não** é evidência de que o modelo descreve a máquina — para isso
serve a validação abaixo.

**Modelo × dado real (`validar_modelo_clp.py`, 18.996 ciclos):**
- **Duração.** Para falhas de limite em P20/P30 (só timers, sem espera variável), a duração prevista
  pelo modelo reproduz o `TEMPOTESTE` real com resíduo de **~1 s** (mediana 1,0 s; **92 de 99 = 93%**
  entre 0 e 3 s). Para falhas depois de P42 o resíduo cresce (mediana 7–13 s) por esperas que o CLP não
  limita (P42 aguardando o vácuo); isso é **reportado, não escondido**.
- **Passos.** Todos os 22 passos do modelo existem no catálogo do software do PC (`tab_processo_passos`).
- **φ5 analítico × calibrado.** O limite derivado dos timers do CLP é mais apertado que o p99 × 1,10 e
  deixaria ~0,7–0,9% dos aprovados de fora — por isso φ5 continua **calibrada empiricamente**; o
  analítico fica como sanidade (`plc_model.t_ciclo_max_analitico`).

### Limites (o que isto não prova)
- **Não há leitura real do CLP.** O grafo vem do código; o banco não tem a sequência de passos, então só
  a **duração** pôde ser conferida contra dado real.
- **Atraso de publicação:** o PC vê a troca de passo com até ~1 s de atraso; passos mais curtos que isso
  podem sumir. As durações medidas têm ±1 s.
- **Cobre frontal (A0) e traseira (A1)**; a embreagem (A2) existe no CLP mas está fora do escopo.
- A traseira tem o modo **sangria** (`80 → 90`, `120 → 80`), incluído no grafo a partir do código; a
  frequência de uso real é desconhecida.

### Como ligar uma fonte real (sem alterar o CLP)
O monitor consome `Evento(t, tipo, valor, passo)`. Um adaptador precisa mapear `DB62` (A0 = frontal,
A1 = traseira):

| Item | A0 (frontal) | A1 (traseira) | tipo |
|---|---|---|---|
| passo | `DB62.DBW56` | `DB62.DBW110` | `passo` |
| status (0 repouso, 1 executando, 2 reprovado, 3 aprovado) | `DBW58` | `DBW112` | `status` |
| falha de processo | `DBD60` | `DBD114` | `falha` |
| valor do passo 20/30/50/60/70/80/85/90 | `DBD70/74/78/82/86/90/94/98` | `DBD124/128/132/136/140/144/148/152` | `resultado` |

Caminhos possíveis, **nenhum altera o programa do CLP**: (a) pedir ao fabricante que o software do PC **grave
as trocas de passo** no banco; (b) captura passiva do tráfego PC↔CLP (espelhamento de porta); (c)
leitura S7 ativa de um segundo PC (PUT/GET já está habilitado) — que é comunicação direta e depende de
autorização da planta.

---

## Equivalência entre os nomes do código e os do artigo

O artigo (v16/v17) numera as condições pela ordem das fases do ciclo; o código manteve os nomes históricos, **sem renomear nada**. Para ler um com o outro:

| Artigo | Condição | Nome no código (`prop`, saída e testes) | Função em `monitor_core.py` |
|---|---|---|---|
| φ1 | janela de P20 | `janela_P20` | `check_janela_na_fase` |
| φ2 | perda máxima em P30 | `perda_P30` | `check_perda_maxima` |
| φ3 | janela de P50 | `phi3` | `check_janela_na_fase` |
| φ4 | perda máxima em P60 | `perda_P60` | `check_perda_maxima` |
| φ5 | janela de P80 | `phi1` | `check_janela_na_fase` |
| φ6 | janela de P90 | `janela_P90` | `check_janela_na_fase` |
| φ7 | rótulo: código 102 (parada no nivelamento) | `phi2` | `check_falha_nao_reportada` |
| φ8 | prazo por passo (tempo × margem + Δ) | `phi4` | `check_phi4_duracao_fases` |
| φ9 | duração do ciclo (P20 → P110, online; TEMPOTESTE, lote) | `phi5` | `check_phi5_duracao_ciclo` |
| φ10 | transições = arestas do grafo do CLP | `phi6` (online) | `check_transicoes_validas` |
| φ10S | sequência fixa da receita | `phi6` (sintético) | `check_phi6_sequencia_ativa` |

Os nomes `phi1` a `phi6` do código **não** coincidem com φ1 a φ6 do artigo (por exemplo, `phi1` do código é a janela de P80 = φ5 do artigo; `phi4` do código é o prazo por passo = φ8). Ao citar números do relatório de validação em lote, traduza por esta tabela.

## As propriedades verificadas

| ID | Regra | Formalização | Fonte do limite |
|----|-------|--------------|--------|
| **φ1** | Durante `P80` (Carga), o valor fica na janela da receita | `G(estado = P80 → MIN_80 ≤ valor < MAX_80)` | receita, **por circuito** |
| **φ2** | O equipamento **não relatou parada do operador no nivelamento** (código 102 — ver seção do CLP) naquele ciclo | `G(ciclo → ID_FALHA ≠ código_falha_nivelamento)` | `tab_falhas_processo`, **por circuito** |
| **φ3** | Durante `P50` (Primeiro Vácuo) | `G(estado = P50 → MIN_50 ≤ valor < MAX_50)` | receita, **por circuito** |
| **φ4** | Cada fase da sequência ativa dura no máximo seu tempo + margem | `G(entrar(fase_i) → F≤T_i_max(sair(fase_i)))` | receita (tempo) **+ margem do monitor** |
| **φ5** | O trecho **automatizado** do ciclo (P20→PROCESS_END) termina a tempo | `G(entrar(P20) → F≤T_ciclo_max(entrar(PROCESS_END)))` | receita (tempo) **+ margem do monitor**; **calibrado empiricamente** contra dado real |
| **φ6 (online)** | Todo par de passos consecutivos do CLP é uma aresta do grafo (nominal **ou** aborto); o ciclo começa em P10 | `G(passo(i−1) → passo(i) ∈ arestas)` — relação de transição | grafo extraído do **código do CLP** (`plc_model.py`), fechado sobre os passos saltáveis |
| **`perda_<FASE>`** | Em `P30` (teste de pressão) e `P60` (teste de vácuo), a **perda** não passa do `TARGET` da receita | `G(estado = FASE → perda ≤ TARGET)` — fronteira **fechada** | `TARGET` da receita = perda máxima (código do CLP), **por circuito** |
| **φ6** | O trace segue exatamente a sequência ativa da receita | conformidade de sequência (não é uma fórmula G/F clássica) | derivada do `ATIVO` de cada fase, por receita |
| **`janela_<FASE>`** | Toda OUTRA fase ativa com `MIN`/`MAX` definidos (ex. `janela_P20`, `janela_P90` na Recipe A) | `G(estado = FASE → MIN ≤ valor < MAX)` | receita, **por circuito** — mesma mecânica de φ1/φ3, ID dinâmico |

> ⚠️ **Fronteira do `MAX` é aberta (`valor < MAX`), não fechada (`valor ≤ MAX`) — assimetria
> confirmada empiricamente, não simplificação.** Ver seção "φ1/φ3/`janela_*`" abaixo.

### φ1/φ3/`janela_*` usam uma única checagem genérica

Todas são checadas pela **mesma função**, [`check_janela_na_fase`](monitor_core.py). Cada fase
ocorre **no máximo uma vez por ciclo**, então `G(...)` e `F(estado)→...` dão no mesmo: se a fase
não ocorre, vacuamente verdadeiro; se ocorre, só importa se o valor está na janela.

> ⚠️ **Nenhum** limiar numérico é fixo no código: todos vêm de
> [`config_receita13.json`](config_receita13.json), por circuito.

**Fronteiras assimétricas — confirmado em escala contra dado real, não por "simetria bonita":**
validando os 8 falsos negativos do relatório anterior, notamos que toda falha real de "VALOR
MÁXIMO ATINGIDO" tinha o valor medido **exatamente igual** ao `MAX` configurado — nosso `v >
maximo` deixava passar. Antes de corrigir, varremos **todas** as ocorrências desse tipo de falha
na receita 13 (não só as 8) e o padrão simétrico para `MIN`:

| Fronteira | Falhas reais avaliáveis | `PV == limite` exatamente | `PV` já do lado errado |
|---|---|---|---|
| `MAX` ("valor máximo atingido") | 518 | **16 (3,1%)** | 502 (96,9%) |
| `MIN` ("valor mínimo não atingido") | 76 | **0 (0%)** | 76 (100%) |

`MAX`: confirmado — quando o valor bate exato no limite, é **sempre** falha real segundo o
próprio equipamento (nenhum ciclo saudável real lê `PV == MAX`, então corrigir não cria falso
positivo novo). `MIN`: **não confirmado** — o equipamento só acusa "mínimo não atingido" quando o
valor fica visivelmente abaixo, nunca exatamente nele. Por isso a correção é **assimétrica**: só
o topo (`MAX`) virou fronteira aberta (`valor < MAX`); a base (`MIN`) continua fechada (`valor ≥
MIN` satisfaz), sem alteração. Ver `check_janela_na_fase` em
[`monitor_core.py`](monitor_core.py) para a evidência completa.

### φ2 — de janela de valor a verificação estrutural

`P100_PV` (Nivelamento) **nunca é gravado** em `tab_resultados` (confirmado no banco inteiro —
nos 121.467 ciclos registrados, incluindo os 18.996 da receita 13) — o PLC tem a tag
(`tab_tags_plc`: `PLC_PC_P100_PV_1/2/3`), mas o valor não chega a ser persistido. **Não é
simplificação nossa** — é limitação real de observabilidade do equipamento. φ2 foi
**redesenhada como verificação estrutural**: confia no diagnóstico que o **próprio equipamento**
grava em `ID_FALHA`:

```
G(ciclo → ID_FALHA ≠ código_falha_nivelamento_do_circuito)
```

O código **é diferente por circuito** (mesmo `CODIGO=102` em `tab_falhas_processo`, id diferente
por processo, e **independente da receita** — é uma convenção por processo): **frontal = `30`**,
**traseira = `70`**. Ver [`monitor_core.check_falha_nao_reportada`](monitor_core.py).

> **Reinterpretação (v6):** pelo código do CLP, o código `102` do catálogo é "FALHA NIVELAMENTO -
> **PROCESSO INTERROMPIDO**": a borda de subida de `BPC1` (parada do cabeçote) no passo 100. φ2 é,
> portanto, uma checagem sobre o **rótulo** do equipamento ("o operador parou no nivelamento"), não
> sobre uma falha de sensor — e esses ciclos ficam na categoria `INTERROMPIDO_OPERADOR` (fora de
> TP/FN). A função e os códigos (30/70) não mudam.

### Margens são decisão do MONITOR, não da receita

A receita só dá o **tempo de posto** de cada fase (campo `TEMPO`), não uma tolerância.

- **φ4** — `T_i_max = tempo_da_receita × 1,20` (tolerância a jitter normal de PLC/K-bus).
- **φ5 (monitor sintético)** — soma dos tempos de receita das fases ativas do trecho
  automatizado (`P20+P30+P50+P60+P80+P90+P100` = **132 s** na Recipe A) × 1,20 = **158,4 s**.
- **φ5 (validação contra dado real)** — **calibrado empiricamente** a partir da distribuição real
  de `TEMPOTESTE` (ver seção de validação abaixo); os dois valores **não precisam bater**, porque
  `TEMPOTESTE` carrega overhead que o trace sintético (construído fase a fase) não tem.

**φ5 mede só o trecho automatizado (P20→PROCESS_END) — não a partir de STANDBY.** STANDBY é
espera indefinida do operador; incluir seu tempo geraria falso positivo toda vez que o operador
demorasse mais entre peças. `TRANSIT` também fica fora do cálculo formal, mas é
**reportado como métrica informativa** no relatório.

> **Resolvido (v8):** STANDBY (P10, repouso) e TRANSIT (P15, trânsito) **não têm temporizador no
> programa do CLP** — esperam o operador e a mecânica. O `T_max` de 10 s / 7 s que φ4 aplicava a eles era
> um placeholder sem base na receita nem no CLP; agora ambos estão **sem prazo** (`t_max = 1e9 s` em
> `config_receita13.json`, o mesmo `LIMITE_SEM_PRAZO` de `plc_model.py`), igual ao monitor online, que
> não limita P0, P10, P15 e P42. O `T_max` de `PROCESS_END` (5 s) coincide com o `T#5s` do passo 120.

---

## Como rodar (monitor sintético)

Requisito: **Python 3.8+**, sem dependência externa.

```bash
python main.py
```

Roda **2 circuitos × 11 cenários** (nominal, φ1, φ2, φ3, `janela_P20`, `janela_P90`, `perda_P30`,
`perda_P60`, `perda_limite`, φ4, estrutural) **+ 1 cenário bônus** (fase desativada aparecendo) = **23
traces**, dos quais **19 têm divergência injetada** (os demais — `nominal` e `perda_limite`, em cada circuito —
devem passar limpos), e imprime:

```
Cenarios com falha injetada          : 19
Falhas corretamente detectadas       : 19
Taxa de deteccao                     : 100.0%
Falsos positivos (cenarios nominais)  : 0  (esperado: 0)
```

Os demais roteiros: `python main_online.py` (monitor online contra o simulador do CLP, 22 cenários por circuito),
`python validar_dados_reais.py --sql <dump> --id-receita 13` (18.996 ciclos reais),
`python validar_modelo_clp.py --sql <dump> --id-receita 13` (modelo do CLP × ciclos reais) e
`python testa_naofinito.py` (NaN e infinito).

### Cenários sintéticos ([`scenarios.py`](scenarios.py))

| Cenário | O que injeta | Deve disparar |
|---|---|---|
| `nominal` | nada | *(nenhuma)* |
| `phi1` | `P80` acima do `MAX` da janela do circuito | φ1 |
| `phi2` | equipamento reporta `ID_FALHA` = código de nivelamento do circuito | φ2 |
| `phi3` | `P50` acima do `MAX` da janela do circuito | φ3 |
| `janela_P20` (novo) | `P20` acima do `MAX` da janela do circuito | `janela_P20` |
| `janela_P90` (novo) | `P90` acima do `MAX` da janela do circuito | `janela_P90` |
| `perda_P30` (novo) | teste de pressão perde `TARGET + 0,5` mbar | `perda_P30` |
| `perda_P60` (novo) | teste de vácuo perde `TARGET + 0,5` mbar | `perda_P60` |
| `perda_limite` (novo, nominal) | `P30`/`P60` com perda **exatamente** `TARGET` — fronteira fechada, **não** viola | nenhuma |
| `phi4` | `P50` dura 80 s (limite 72 s) | φ4 |
| `estrutural` | `P50` entra e **nunca sai** (ciclo trava) | φ4 + φ5 + φ6 |
| `fase_desativada` (bônus) | `P70` (desativada nesta receita) injetada após `P50` | φ6 (+ φ4) |

O cenário `estrutural` trava em `P50` (60 s) — simulando tematicamente a falha real de
comunicação (K-bus) que motivou o projeto. O bônus usa `P70` (não mais `P60`, que agora é fase
ativa legítima na Recipe A) para testar "fase desativada aparecendo".

---

## Validação contra dados reais de produção

O monitor foi validado contra os **18.996 ciclos reais** com `ID_RECEITA=13` em `tab_resultados`
(frontal+traseira — embreagem fora do escopo), comparando o veredito do monitor com o que a
**própria máquina** registrou (`STATUS`/`ID_FALHA`):

```bash
python validar_dados_reais.py --sql "<caminho para dump_sintetico.sql>" --id-receita 13
```

Roda em **~6–9 s** — o dump é lido **uma única
vez** com [`sql_dump_reader.DumpFile`](sql_dump_reader.py) e reusado pelas 3 tabelas necessárias
(`tab_falhas_processo`, `tab_receita_parametros`, `tab_resultados`), em vez de reabrir o arquivo
(~64 MB) a cada leitura.

**Limiares e sequência ativa dinâmicos por revisão** ([`receita_sql.py`](receita_sql.py)): a
receita 13 tem **326 revisões** em `tab_receita_parametros`. Para cada ciclo real,
`carregar_limiares(indice, ID_PARAMETRO)` busca a revisão exata que valia naquele momento
(`tab_resultados.ID_PARAMETRO → tab_receita_parametros.ID_RECEITA_PARAMETRO`), e
`fases_com_janela`/`sequencia_ativa_da_revisao` derivam quais fases checar **daquela revisão
específica** — nunca assumindo a revisão ativa de hoje nem uma lista fixa.

**Confirmado de novo, não presumido:** `P100_TEMPO` continua em milissegundos e as demais fases
em segundos direto, nos dois circuitos (`receita_sql.calcular_t_ciclo_max`).

**Limitação confirmada: φ4 e φ6 não são avaliáveis contra dado real, nem via
`tab_falhas_registro`** — `tab_resultados` só guarda um timestamp por ciclo e uma duração total.
Cruzando as 1.189 falhas reais da receita 13 com o log `tab_falhas_registro` (~91 mil eventos,
mesmo `ID_FALHA` e processo), o `DATA_FALHA` coincide com o **fim do ciclo**
(`DATAHORATESTE + TEMPOTESTE`): 897 casos (75%) a ≤ 2 s (353 exatos; 1–2 s é arredondamento de
`TEMPOTESTE`) e mais 44 a ≤ 10 s; 220 não têm evento na janela do ciclo e 28 nem têm linha no log.
Nenhum traz um timestamp intermediário utilizável como "entrada de fase" (1 caso ambíguo).
Nenhuma tabela do banco preserva duração por fase.

### φ5 — calibrado empiricamente para a receita 13

| Circuito | n (ciclos sem falha) | p99 | `T_ciclo_max` calibrado (p99 × 1,10) |
|---|---|---|---|
| frontal | 8.888 | 262 s | **288,2 s** |
| traseira | 8.919 | 259 s | **284,9 s** |

Critério: p99 + 10% (não o máximo, que é um ponto único e frágil — ver `validar_dados_reais.py`).
Os números são **recalculados a cada execução** a partir da própria distribuição de `TEMPOTESTE`
(`calcular_calibracao_phi5`), nunca hardcoded.

### Resultado (18.996 ciclos lidos; 18.600 em TP/FN/FP/TN, 28 em `ANOMALIA_ROTULAGEM`, 368 em `INTERROMPIDO_OPERADOR`)

| Métrica | v3–v5 (sem código do CLP) | **v6** |
|---|---|---|
| Verdadeiro positivo — violações reais | 96,0 % (1.114/1.161)¹ | **99,9 %** (792/793) |
| Falso negativo | 47 | **1** |
| Falso positivo | 0,5 % (90/17.807) | **0,5 %** (90/17.807) — inalterado |
| Falhas fora do escopo das checagens | 45 | **0** |

¹ misturava 368 paradas do operador (364 "pegas por acidente") com violações reais.

Adicionar **só** `perda_P30`/`perda_P60` (sem reclassificar as interrupções) já levava os FN de 47
para 5 (TP 1.114 → 1.156) **sem nenhum falso positivo novo**; a reclassificação das interrupções
(itens abaixo) leva a 792 TP / 1 FN sobre as violações reais.

**`ANOMALIA_ROTULAGEM` (28 ciclos, categoria própria, fora de TP/FN/FP/TN):** `ID_FALHA` gravado
bate com o código "sem falha" de **outro** processo (ex. traseira com `ID_FALHA=0`, código do
frontal). Espalhado por 24 datas diferentes entre 2022 e 2026 — sugere um bug de software
recorrente, não um evento isolado.

**`INTERROMPIDO_OPERADOR` (368 ciclos, categoria própria):** códigos "PROCESSO INTERROMPIDO" —
o **operador apertou `BPC1`** (ver seção do CLP). Distribuição: 138 em P50 (52), 78 em P40 (42),
77 em P20 (22), 53 no nivelamento (102), 13 em P30 (32), 4 em P70 (72), 4 em P80 (82), 1 em P60
(62). O monitor sinaliza alguma propriedade em 364/368 **por acidente** (PVs zerados depois do
corte, φ5); a φ2 (baseada no rótulo) sinaliza os 53 de código 102. **Não há detecção própria de
"corte pelo operador" sem timestamp por fase** — é o caso de uso da φ6 online, que depende de uma fonte real de passos (seção "Monitor ONLINE").

**1 falso negativo restante (violação real):** `ID_RESULTADO` 113096, frontal, "TESTE DE VÁCUO -
VALOR MÁXIMO ATINGIDO" (61), com perda de P60 = 0,96 mbar ≤ TARGET (1,00). Possível diferença
entre a leitura de início usada pelo CLP e o PV arredondado gravado — não investigado (1 caso).

**Sobre a φ6 e o `VALORES`.** Os 2 casos "EVACUAÇÃO - PROCESSO INTERROMPIDO" (106869/110618) que
motivaram uma tentativa de aproximar φ6 via `VALORES` são justamente paradas do operador. A
heurística (fase ativa com janela lendo `0,00` depois de uma fase com valor real) **acertava os
dois alvos**, mas gerava **142–145 falsos positivos novos** (nesta receita `MIN(P80) = 0,00`, então
`P80 = 0,00` é leitura legítima e comum) — **rejeitada**; φ6 segue N/A contra dado real. Ver
`validar_dados_reais.py` para o registro do experimento.

**90 falsos positivos — causa raiz majoritariamente identificada:** ~28% (25 de 90, mais um bloco
adicional com `TEMPOTESTE` de 1–2 s) vêm de janelas violadas por um `PV` lido como `0,00` (ou
próximo) quando o `MIN` da janela é `> 0` — não parece medição real, e sim um ciclo que
**provavelmente não rodou o teste de fato** (vários com `TEMPOTESTE ≤ 0`, incluindo os 4 valores
negativos confirmados no banco). 59 dos restantes são só `φ5` (dentro do esperado — calibração por
percentil sempre deixa passar os poucos pontos acima do p99). Não alteramos a lógica de janela
para "perdoar" leituras zero sem confirmar essa hipótese com a engenharia — mascarar um `0,00`
legítimo seria pior que reportar o falso positivo.

Detalhe completo (todos os casos, com timestamp e propriedade) em
[`relatorio_validacao_real.md`](relatorio_validacao_real.md) — é o material-base para a Seção V
do artigo.

---

## Scripts novos (melhorias de nov/2026) e como repetir

| Item | Arquivo | Comando | Saída |
|---|---|---|---|
| Linhas de base ingênuas | `baseline_limiares.py` (+ `relatorios_lote.py`) | `python validar_dados_reais.py --sql DUMP --com-baselines` | `resultados/baselines/` |
| Divisão cronológica projeto/teste | `validar_dados_reais.py` → `analise_dumps.py` | `... --data-corte AAAA-MM-DD` ou `--fracao-projeto 0.5` | `resultados/divisao_cronologica/` |
| Auditoria, concordâncias/discordâncias, ABORTADO_REGISTRADO_APROVADO | `relatorios_lote.py` | `... --auditoria` | `resultados/auditoria/` |
| DADO_INVALIDO | `relatorios_lote.py`, `investiga_residuos_negativos.py` | `... --invalidos`; `python investiga_residuos_negativos.py --sql DUMP` | `resultados/dados_invalidos/` |
| Sensibilidade (φ9 no dado real; φ8 só no simulador) | `sensibilidade.py` | `python sensibilidade.py --sql DUMP` | `resultados/sensibilidade/` |
| Hipótese do arredondamento em MAX | `testa_fronteira_real32.py` (usa numpy) | `python testa_fronteira_real32.py --sql DUMP` | `resultados/fronteira/` |
| Online × lote (Hypothesis) | `tests/test_online_vs_lote.py` | `python tests/test_online_vs_lote.py 3000` | saída no terminal; resumo em `resultados/online_vs_lote/` |
| Tabelas III–VI e números do texto | `gerar_tabelas.py` | `python gerar_tabelas.py --sql DUMP` | `resultados/tabelas.md` (com SHA-256 do dump e versão do ESBMC) |
| Núcleo em C no lote (`--nucleo c`) | `nucleo_c.py`, `construir_nucleo_c.py` | `python construir_nucleo_c.py` e depois `python validar_dados_reais.py --sql DUMP --nucleo c` | **executado em 05/11/2026** (clang 23.1.5 + MSVC Build Tools 14.44): matriz TP/FN/FP/TN e os 9 arquivos por ciclo de `resultados/nucleo_c/` idênticos aos de `--nucleo py` (byte a byte) |
| Núcleo em C sob ASan + UBSan | `tests/test_sanitizers_c.py`, `tests/sanitizers_driver.c` | `python tests/test_sanitizers_c.py --casos 20000 --semente 1` (e `--controle`) | **executado**: 3 sementes × 8 funções × 20.000 casos (traços até 14, grafos até 35 arestas, NaN/±∞): 0 achados, 0 divergências C × Python; controle negativo (`i <= n` plantado) acusado como `heap-buffer-overflow`. Aleatório, não exaustivo; UBSan sem controle negativo próprio (`resultados/sanitizers/`) |
| Mutação automática de `c/monitor_core.c` | `mutacao.py` (usa o ESBMC) | `python mutacao.py [--manuais] [--workers 4] [--timeout 240]` | `resultados/mutacao/` |
| Grafo do CLP × PDF da listagem | `extrai_grafo.py` (pymupdf ou pdftotext) | `python extrai_grafo.py --pdf "listagem_clp.pdf"` | `resultados/grafo/extracao_grafo.md` |
| Adaptador DB62 (somente leitura, **não executado na planta**) | `adaptador_db62.py`, `tests/test_adaptador_db62.py` | exige `--autorizado-pela-planta` e `RV_AUTORIZACAO_PLANTA=sim` | CSV `t;tipo;valor;passo;iso` |
| Importador de log de passos do fabricante | `importa_log_passo.py`, `tests/test_importa_log_passo.py` | `python importa_log_passo.py --log LOG --circuito frontal --saida eventos.csv --avaliar` | CSV de eventos |
| Receitas do banco (ciclos por receita, receita B) | `analise_por_receita.py` | `python analise_por_receita.py --sql DUMP --receitas 13 39` | `analise_por_receita_resultado.txt` |
| **v19, item 1** Contrato `violado ∈ {0,1}` e ramo de violação nos harnesses | `c/harness_*.c` | `bash c/rodar_verificacao.sh` | `c/resultado_verificacao.txt` (528 propriedades); backup dos harnesses antigos em `resultados/harness_v19/c_antes/` |
| **v19, item 2** Mutação de φ8 (`P###`) e consolidação | `mutacao.py --so-phi4 --timeout-phi4 3600`, `consolida_mutacao.py` | `python mutacao.py --workers 6 --rotulo _v19`; `python mutacao.py --so-phi4 --timeout-phi4 3600 --rotulo _v19_phi8`; `python consolida_mutacao.py` | `resultados/mutacao/mutacao_consolidada_v19.md/.csv` |
| **v19, item 3** Online monótono sobre prefixos | `online_monitor.py`, `tests/test_online_monotonia.py` | `python -m pytest tests/test_online_monotonia.py tests/test_online_vs_lote.py` | `resultados/online_monotonia/`, `resultados/online_vs_lote/` |
| **v19, item 4** SPC robusto, McNemar exato, Wilson, bootstrap por bloco | `baseline_estat.py` (numpy, scipy) | `python baseline_estat.py --sql DUMP [--bootstrap 5000]` | `resultados/baselines/spc_robusto_e_diagnostico.md`, `pareado_e_bootstrap.md` e CSV |
| **v19, item 5** Resíduos negativos de P50 | `investiga_residuos_p50.py` | `python investiga_residuos_p50.py --sql DUMP --pdf "listagem do CLP.pdf"` | `resultados/residuos_p50/` |
| **v19, item 6** Pacote de auditoria humana (classes **não** preenchidas) | `amostra_auditoria.py`, `concordancia_auditoria.py` | `python amostra_auditoria.py --sql DUMP`; depois `python concordancia_auditoria.py` (ou `--autoteste`) | `resultados/auditoria/amostra_auditoria.csv` (+ gabarito, que **não** vai aos avaliadores) |
| **v19, item 7** Suplemento anônimo e dados sintéticos | `gerar_dados_sinteticos.py`, `monta_suplemento.py`, `verifica_suplemento.py` | `python monta_suplemento.py` e, dentro de `suplemento/`, `python verifica_suplemento.py` | `suplemento/` (sem dados reais; `LEIA-ME.md`) |

Dependências opcionais (só para esses scripts, não para o núcleo nem para `main.py`): `numpy`, `scipy`, `hypothesis`, `pytest`, `pymupdf` — ver `requirements-dev.txt`.
Os relatórios novos ficam em `resultados/` e **não alteram** `relatorio_validacao_real.md` (os números legados continuam: TP 864 / FN 1 / FP 96 / TN 18.338 no dump de 04/11/2026).

## k-indução (execução à parte; escopo das provas inalterado)

A suíte principal é BMC com `--unwind` fixo. A k-indução (`--k-induction --max-k-step 50 --overflow-check`, com `--nan-check` exceto nos harnesses de φ8) foi executada
duas vezes: (1) ESBMC **8.6.0 para Linux com Bitwuzla** (versão que o texto de [18] descreve, com `--interval-analysis` disponível) e (2) ESBMC **8.5.0 para Windows com Z3**, a mesma
versão da suíte BMC, cujo log está em `c/resultado_kinducao.txt`. O log da execução (1) não está nesta pasta; o artigo cita seus resultados e os tempos não se comparam com os do 8.5.0.
Resultado: os harnesses de φ7, perda, janelas, φ9, φ10S, φ10 online e não finitos concluíram com sucesso **pela condição de avanço** (forward condition), com k de 1 a 25;
o k é sempre o limite de tamanho do traço do harness + 1, ou seja, a prova é por esgotamento do desdobramento e **não** por indução sobre traços de tamanho ilimitado.
A prova de completude de φ8 não teve veredito em 1.800 s. Nove mutantes manuais de `monitor_core.c` foram reprovados em BMC e em k-indução (exceto o M6, de φ8, sem veredito).
Remover o limite de tamanho do traço (harnesses com `n` simbólico) continua em aberto.

## Monitor online: acusações irrevogáveis e corretas sobre prefixos (v19, item 3)

**Problema (v18).** Com o traço P10, P110, P20, P110 o monitor online acusava `phi5` (φ9 do artigo, duração do ciclo) no prefixo [10, 110, 20], que o lote, vendo o traço completo, não acusava.
Causa: o online usava "P110 aparece em **algum** ponto do traço" para decidir se o ciclo já terminou; `check_phi5_duracao_ciclo` procura o fim só **depois** do primeiro P20 e, por
desenho, trata "ciclo que não terminou" como violação. (O online não retirava a acusação: `MonitorOnline.violacoes` só cresce; o que existia era uma acusação **prematura**, não sustentada
pelo traço completo. Um monitor de RV com semântica de três valores só pode emitir `VIOLADO` quando nenhuma extensão do prefixo pode desfazê-lo.)

**Decisão: opção (a), corrigir o online; o núcleo não muda** (portanto, sem nova rodada do ESBMC por este item). Em `online_monitor.py::tick`, o fim do ciclo passou a ser "um P110 **depois**
da primeira entrada em P20"; sem ele, o ciclo está *pendente* e φ9 só é acusada quando o tempo decorrido desde P20 passa de `t_ciclo_max`, o que é irrevogável (a duração só cresce).
A mesma especificação foi corrigida na `avalia_lote` do teste (ela tinha o mesmo predicado). A opção (b), marcar `PROVISORIA`, foi descartada: a causa era um predicado errado, e não uma incerteza do monitor.

**Testes** (`python tests/test_online_monotonia.py 3000`, `python tests/test_online_vs_lote.py 3000`, ou `python -m pytest tests`):
`test_prefixo_p10_p110_p20_nao_acusa_phi9` (reproduz o caso), `test_phi9_prazo_estourado_e_irrevogavel`, e `test_monotonia_e_equivalencia_sobre_prefixos` (Hypothesis): para **cada prefixo** de um traço gerado
(1) a lista de violações do online é *append-only*; (2) o conjunto de propriedades violadas do online é igual ao da avaliação em lote sobre o mesmo prefixo; (3) o conjunto em lote só cresce com o prefixo.
O log do teste contra o código **antigo** (que falha, como esperado) está em `resultados/online_monotonia/antes_da_correcao.txt` e o do código novo em `depois_da_correcao.txt`;
`main_online.py` dá o mesmo resultado de antes (32/32, 0 FP, 24/24), conferido byte a byte.
Limite: a propriedade vale para os traços gerados (circuito, passos válidos ou não, durações e valores), e não para qualquer traço possível.

## Estrutura dos arquivos

```
rv_monitor/
├── automaton.py           # fases conhecidas + build_active_sequence() (generico, por receita)
├── trace_format.py        # formato do trace (PhaseRecord, Trace) — LER antes de adaptar o CSV
├── config.py               # carrega config_receita13.json -> CircuitConfig (por circuito)
├── config_receita13.json   # MIN/ALVO/MAX + tempos + sequencia ativa por circuito — receita 13 "Recipe A"
├── monitor_core.py         # NUCLEO: phi1-6 + janela generica, estilo "pro-C" (fonte da Fase 2)
├── monitor.py               # orquestracao: Trace + CircuitConfig -> nucleo -> resultado legivel
├── scenarios.py             # gerador dos 23 traces sinteticos (2 circuitos x 11 + 1 bonus)
├── main.py                  # roda tudo (cenarios sinteticos), imprime relatorio + metricas
├── sql_dump_reader.py       # DumpFile: le o dump UMA VEZ, reusa entre tabelas (performance)
├── receita_sql.py           # limiares + sequencia ativa + janelas DINAMICOS por revisao
├── validar_dados_reais.py   # valida contra os 18.996 ciclos reais de tab_resultados
├── plc_model.py             # (v7) o CLP: passos, grafo de transicoes, timers
├── online_monitor.py        # (v7) monitor ONLINE de phi4/phi6 sobre um fluxo de eventos
├── plc_simulator.py         # (v7) simulador do fluxo de passos que o CLP publica
├── main_online.py           # (v7) roda o monitor online contra o simulador
├── validar_modelo_clp.py    # (v7) valida o modelo do CLP contra os ciclos reais (sem CLP)
├── relatorio_modelo_clp.md  # saida de validar_modelo_clp.py
├── relatorio_validacao_real.md  # saida de validar_dados_reais.py -- insumo da Secao V
├── c/                       # FASE 2: nucleo em C + verificacao ESBMC (ver c/RELATORIO_FASE2.md)
└── README.md
```

---

## Formato do trace de entrada

Cada **ciclo** é um `Trace` (ver [`trace_format.py`](trace_format.py)):

- `records`: lista de `PhaseRecord`, uma por fase da sequência ativa, **em ordem**;
- `circuito`: `"frontal"` ou `"traseira"` — define qual `CircuitConfig` usar;
- `descricao`: rótulo do cenário (só para o relatório);
- `id_falha_relatada`: código de falha que o **equipamento** reportou para o ciclo (campo
  `ID_FALHA` de `tab_resultados`) — usado por φ2. `0` por padrão (nenhuma falha).

Cada `PhaseRecord`:

| campo | tipo | unidade | significado |
|---|---|---|---|
| `estado` | `str` | — | código da fase (`"P50"`, `"P80"`, ...) — bate com `automaton.Phase` |
| `timestamp_entrada` | `float` | s | instante em que a fase começou |
| `timestamp_saida` | `float` ou `None` | s | instante em que terminou; `None` ⇒ fase não terminou |
| `valor_mbar` | `float` | mbar | valor medido nessa fase |

---

## Quando o CSV real de produção chegar

1. **Parser de entrada** — escrever `parse_csv(caminho) -> Trace` que agrupa por fase, extrai
   `timestamp_entrada`/`timestamp_saida`, pega o **valor mais desfavorável** em relação à janela
   da fase para `valor_mbar`, identifica o **circuito** e monta o `Trace`.
2. **Tempos e janelas reais de produção** (se diferentes da receita cadastrada) — ajustar
   `config_receita13.json`. Nenhum `.py` muda.
3. **Gráficos da Seção V** — a partir do relatório de `main.py` e de
   `relatorio_validacao_real.md`, por circuito.

---

## Fase 2 — núcleo em C + ESBMC (concluída, ver `c/`)

Feita só depois do modelo/dados da receita corrente estarem fechados (v2/v3), como planejado —
o núcleo em C reflete a versão final e generalizada do autômato (fases ativas/janelas por
receita), não uma versão específica de uma receita só.

[`c/monitor_core.c`](c/monitor_core.c) é o porte linha-a-linha de `monitor_core.py` (mesma
fronteira de MAX aberta, mesmo contrato de retorno `CheckResult`), verificado com **ESBMC 8.5.0**:

- **Diferencial**: 1.200 casos reais da receita 13 amostrados de `tab_resultados`
  (φ1/φ2/φ3/φ5/`perda_P30`/`perda_P60`) **+ 300 traces de passos** gerados sobre o grafo do CLP
  (φ6 online) — C e Python concordam em **100%** dos casos (6.000 comparações, 0 divergências).
- **Simbólico**: as 6 propriedades + `perda_<FASE>` verificadas com `nondet_*`/`__ESBMC_assume` (faixas informadas
  pelo dado real onde existe, pela config sintética onde não existe — φ4) — **todas**
  `VERIFICATION SUCCESSFUL` (405 propriedades simbólicas + 123 do diferencial = 528, 10 execuções, 0 falhas; inclui a φ6 online, a φ4 com `num_estados` simbólico e a prova de NaN/∞ = violação), incluindo corretude funcional (não só ausência de bug de memória).

### Reprodutibilidade da verificação: comandos exatos, opções, faixas e tamanho do núcleo

Tudo abaixo foi extraído de [`c/rodar_verificacao.sh`](c/rodar_verificacao.sh), dos harnesses e da saída real do
ESBMC 8.5.0 (`c/resultado_verificacao.txt`) — nada é estimado.

**Comando.** Toda execução é
`esbmc <harness>.c monitor_core.c --unwind N --overflow-check --nan-check --multi-property` — **exceto φ4**, que roda
sem `--nan-check` (ver abaixo). O `N` é o da tabela. Rodar tudo: `bash c/rodar_verificacao.sh` (≈ 45 min numa máquina parada); rodar só alguns
passos: `SO_PASSOS="4a 4b" bash c/rodar_verificacao.sh`. Exemplo completo:

```
esbmc harness_perda.c monitor_core.c --unwind 10 --overflow-check --nan-check --multi-property
```

| # | Verificação | Arquivos | `--unwind` | Limites do harness | Propriedades | Tempo |
|---|---|---|---|---|---|---|
| 1 | Diferencial (1.500 casos) | `diferencial.c` + `amostra_*.h` | 470 | maior loop = 467 casos de janela | 123 | 566 s |
| 2 | φ1, φ3, φJ (janela) | `harness_janela.c` | 10 | `MAX_N = 8` | 37 | 47 s |
| 2b | φL (perda P30/P60) | `harness_perda.c` | 10 | `MAX_N = 8` | 38 | 7 s |
| 3 | φ2 | `harness_phi2.c` | 5 | sem loops | 8 | 1 s |
| 4a | φ4 soundness *(sem `--nan-check`)* | `harness_phi4_soundness.c` | 27 | `MAX_N = 8`, `MAX_ESTADOS = 24` | 47 | 1.762 s |
| 4b | φ4 completude *(sem `--nan-check`)* | `harness_phi4_completude.c` | 27 | `MAX_N = 8`, `MAX_ESTADOS = 24` | 43 | 162 s |
| 5 | φ5 | `harness_phi5.c` | 10 | `MAX_N = 8` | 65 | 35 s |
| 6 | φ6S (sequência fixa) | `harness_phi6.c` | 15 | `MAX_N = 12` | 35 | 48 s |
| 7 | φ6 (transições, online) | `harness_transicoes.c` | 14 | `MAX_N = 6`, `MAX_E = 6` | 72 | 57 s |
| 8 | **NaN/∞ = violação** | `harness_naofinito.c` | 6 | `double` **sem faixa** | 60 | 3 s |

**Total (v19): 10 execuções, 405 propriedades simbólicas + 123 do diferencial = 528, 0 falhas, 2.688 s (≈ 45 min; 2.691 s de parede).** Tempos de parede de uma única
execução sequencial e limpa em 05/11/2026 (notebook Intel Core 7 150U, 12 threads, sem suspensão e sem outro processo pesado; log em `c/resultado_verificacao.txt`).
Na v18 (22/10/2026) eram 513 propriedades (390 + 123) em 2.595 s; as 15 propriedades a mais vêm da asserção do contrato `violado ∈ {0,1}` (seção abaixo). Uma execução
anterior no mesmo dia, sob carga de fundo, somou 4.946 s com as mesmas contagens (`resultados/harness_v19/suite_v19_saida.txt`): os tempos variam com a carga, as propriedades não.
A execução original de 14/10 somou ≈ 3.680 s, em duas partes, porque a primeira tentativa, com `--nan-check` também em φ4, não terminou em 35 min.
A guarda de não finitos em φ4 custa ≈ 10 % da prova de soundness (1.653 s sem a guarda, 44 propriedades, medida em 22/10; 1.762 s com ela e a asserção nova, 47).

O `--unwind` é sempre maior que o maior loop do harness + função (`MAX_N`, `MAX_ESTADOS` ou o nº de casos do
diferencial, mais folga), e nenhuma execução reprovou uma *unwinding assertion* — ou seja, o limite cobre todos os
loops do núcleo, e o resultado `SUCCESSFUL` vale **dentro dos tamanhos máximos de traço do harness** (`MAX_N`/`MAX_E`, abaixo) e das faixas de valor assumidas; acima desses tamanhos a evidência é o teste diferencial, e não a prova.

**Contrato `violado ∈ {0,1}` (v19, item 1).** Na v18 os harnesses afirmavam `violado == 0` (ou o contrário) e tratavam o resto como violação; um núcleo que devolvesse
`violado = 2` passava, embora os chamadores comparem `violado == 1`. Agora cada harness afirma `res.violado == 0 || res.violado == 1` depois de cada `check_*`, e os de janela e de
perda também afirmam `violado == 1` no ramo de violação. Resultado: 528 propriedades, 0 falhas; os quatro mutantes que a mutação automática da v18 apontava como lacuna dessa prova
(G023, G029, G049, G137) passam a ser mortos (`resultados/mutacao/mutacao_consolidada_v19.md`). O núcleo `monitor_core.c/.h` não mudou; os harnesses antigos estão em `resultados/harness_v19/c_antes/`.

**Mutação automática (v19, item 2).** 211 mutantes de `monitor_core.c` (180 das demais funções + 31 de φ8, `P###`), contra os harnesses novos: **190 mortos, 8 sobreviventes, 13 sem conclusão**
(taxa de mortes = mortos / (mortos + sobreviventes) = 96,0 %). Sem φ8: 172 mortos e 8 sobreviventes (95,6 %; v18: 92,7 %, com 15 sem conclusão por timeout de 240 s sob carga, agora reexecutados
com 1.800 s e todos mortos). φ8: 18 mortos, 0 sobreviventes, 13 sem conclusão (3.600 s; quase todos na prova de soundness, a mais cara) — esses 13 **não** contam como mortos. Os 8 sobreviventes são os da v18
que não eram lacuna da prova (3 equivalentes, 4 informativos, 1 fora do escopo). Por função: falha 8/8, janela 26/28, perda 20/20, φ8 18/18 (13 sem conclusão), φ9 45/49, φ6 27/28, transições 38/39, não finito 8/8.
Relatório: `resultados/mutacao/mutacao_consolidada_v19.md`; tempos limite e processos de cada campanha em `resultados/mutacao/v19_*.txt`.

**Opções do ESBMC — o que está ligado, o que é padrão e o que NÃO usamos.**

| Item | Situação |
|---|---|
| Solver | **Z3 v4.13.3**, o padrão do ESBMC (a saída diz "No solver specified; defaulting to z3"; nenhum `--z3`/`--bitwuzla` foi passado) |
| *Unwinding assertions* | **ligadas** (padrão; nunca passamos `--no-unwinding-assertions`). Aparecem como a propriedade `unwinding assertion loop N` |
| `--overflow-check` | **ligada** em todas. Gera as propriedades `arithmetic overflow on add/neg/…` para inteiros **com sinal** e `arithmetic overflow on floating-point ieee_*` para `double` |
| `--unsigned-overflow-check` | não usada — o núcleo só tem `int` e `double`, nenhum tipo sem sinal |
| `--nan-check` | **ligada** nos passos 1–3 e 5–8: acrescenta uma propriedade em cada operação de ponto flutuante que possa produzir NaN. **Desligada só em φ4** (passos 4a/4b): lá ela multiplica o custo da prova (4a não terminou em 35 min) e é dispensável — o núcleo rejeita `t_in`/`t_out`/limite não finitos **antes** da subtração, duas grandezas finitas não dão NaN, o estouro para ∞ segue coberto por `--overflow-check`, e `harness_naofinito.c` (com `--nan-check`) prova a guarda |
| `--multi-property` | **ligada**: cada propriedade é resolvida e reportada separadamente (daí "N of M properties failed") |
| Limites de array / ponteiros / divisão por zero | **padrão do ESBMC** (ligados): as propriedades `array bounds violated …` e `dereference failure …` aparecem na saída; não passamos `--no-bounds-check`, `--no-pointer-check` nem `--no-div-by-zero-check`. O núcleo não tem divisão |
| Ponto flutuante | `--floatbv` (padrão): `double` codificado na **teoria SMT de ponto flutuante** (IEEE 754, binário de 64 bits), arredondamento **para o mais próximo** (`--round-to-nearest`, padrão). Não usamos `--fp2bv`, `--fixedbv` nem `--ir`/`--ir-ieee` (aritmética inteira/real), que não são IEEE |
| Estratégia | BMC simples com `--unwind` fixo na suíte principal; **não** usamos `--incremental-bmc` nem `--memory-leak-check` (o núcleo não aloca memória). A k-indução foi executada à parte (seção "k-indução", abaixo) e não muda o escopo das provas |

**NaN e infinito = violação (corrigido na v8).**
- **Política:** uma leitura NaN ou ±∞ não é um valor medido (sensor com defeito, campo corrompido, parse de texto):
  aceitá-la como "sem violação" mascararia o pior caso. Por isso `nao_finito(x)` (`x != x || x > DBL_MAX || x < -DBL_MAX`;
  sem `libc`) é testado na **entrada** de `check_janela_na_fase`, `check_perda_maxima`, `check_phi4_duracao_fases` e
  `check_phi5_duracao_ciclo` — no C e no Python —, e um dado ou limite não finito é **violação**. Antes, NaN passava por
  todas as comparações (`v < min` e `v >= max` são ambas falsas) e era aceito.

| Função | NaN | +∞ | −∞ | Antes (v7) |
|---|---|---|---|---|
| `check_janela_na_fase` | **viola** | viola | viola | NaN passava |
| `check_perda_maxima` | **viola** | viola | **viola** | NaN passava; −∞ passava |
| `check_phi4_duracao_fases` (`t_in`, `t_out`) | **viola** | viola | **viola** | duração NaN passava |
| `check_phi5_duracao_ciclo` (início, fim, último `t_out`) | **viola** | viola | **viola** | NaN passava |

  O sentinela `TIMESTAMP_INEXISTENTE = -1.0` é finito e continua seguindo o caso "a fase nunca saiu". Limites/parâmetros
  de receita não finitos também reprovam (não há como avaliar contra eles). `check_phi5` no lote
  (`validar_dados_reais.py`) usa `core.nao_finito` no teste de `TEMPOTESTE`.
- **Prova:** `harness_naofinito.c` deixa o dado como um `double` **sem faixa**, com a única premissa de ser não finito
  (as premissas usam um predicado `NF` *independente* de `nao_finito`, senão um defeito na função excluiria os casos ruins e
  a prova passaria vazia), e prova que cada função o reprova — 55 propriedades. Três mutantes foram reprovados (perda sem
  guarda; φ4 ignorando `t_out`; `nao_finito` sem detectar NaN). Esse último passou **vazio** na primeira versão do harness
  (premissa usando a própria função) — achado e corrigido.
- **Teste Python:** `python testa_naofinito.py` (espelha o harness no `monitor_core.py` e confere que o comportamento
  finito não mudou). Regressões: sintético 19/19, dado real TP 792 / FN 1 / FP 90 / TN 17.717 — idênticos.
- **Nos dados reais** não há NaN/∞: dos 18.996 ciclos, **0** valores de PV ou de `TEMPOTESTE` são não finitos (PV de −50,0 a
  1054,0; `TEMPOTESTE` de −1008 a 3031 s, o que justifica as faixas dos harnesses). A correção é defesa contra um leitor de
  dados defeituoso, não uma mudança nos resultados.

**Faixas assumidas (`__ESBMC_assume`) por harness** — as provas valem para *qualquer* valor **finito** dentro delas
(os não finitos são cobertos pelo passo 8):

| Harness | Faixas |
|---|---|
| `harness_janela.c` | `0 ≤ n ≤ 8`; `0 ≤ idx_fase < 13`; `-10 ≤ minimo ≤ 500`; `minimo < maximo ≤ 2000`; `0 ≤ states[i] < 13`; `-50 ≤ valor[i] ≤ 3000` |
| `harness_perda.c` | `0 ≤ n ≤ 8`; `0 ≤ idx_fase < 13`; `0 ≤ limite ≤ 500`; `0 ≤ states[i] < 13`; `-50 ≤ valor[i] ≤ 3000` |
| `harness_phi2.c` | `0 ≤ id_falha_ciclo ≤ 1000`; `0 ≤ codigo_falha_proibido ≤ 1000` (só inteiros) |
| `harness_phi4_*.c` | `0 ≤ n ≤ 8`; `1 ≤ num_estados ≤ 24`; `0 ≤ t_max_por_fase[i] ≤ 300`; `0 ≤ t_in[i] ≤ 1000`; `t_out[i] = -1` (sentinela "não saiu") **ou** `0 ≤ t_out[i] ≤ 1000`; `states[i]` **sem restrição** (qualquer `int`, para provar a guarda de limites) |
| `harness_phi5.c` | `0 ≤ n ≤ 8`; `0 < t_ciclo_max ≤ 1000`; `0 ≤ states[i] < 13`; `-1200 ≤ t_in[i] ≤ 4000`; `t_out[i] = -1` ou `-1200 ≤ t_out[i] ≤ 4000` (cobre o `TEMPOTESTE` negativo real) |
| `harness_phi6.c` | `0 ≤ n ≤ 12`; `0 ≤ num_active ≤ 12`; `0 ≤ active_sequence[i] < 13` |
| `harness_transicoes.c` | `0 ≤ n ≤ 6`; `0 ≤ ne ≤ 6`; `-1 ≤ inicial < 22`; `0 ≤ states[i], edge_from[k], edge_to[k] < 22` |
| `harness_naofinito.c` | dado (`v`): **NaN, +∞ ou −∞** (sem faixa); parâmetros (`minimo`, `maximo`, `limite`, `tmax`, timestamp finito `fin`): finitos, sem outra restrição; `0 ≤ idx < 13` |
| `diferencial.c` | **sem** `nondet`/`assume`: 1.500 casos concretos (467 janela + 303 perda + 41 φ2 + 389 φ5 + 300 traces de passos) |

**Tamanho do núcleo em C** (linhas contadas nos arquivos atuais; "código" exclui comentários e linhas em branco):

| Arquivo | Linhas | Observação |
|---|---|---|
| `c/monitor_core.c` | **236** (≈ 210 de código) | `nao_finito` + 7 funções |
| `c/monitor_core.h` | 113 | contrato, `CheckResult`, constantes, `DBL_MAX_C` |
| `nao_finito` | 11–15 (5) | guarda de entrada não finita |
| `check_janela_na_fase` | 16–48 (33) | φ1, φ3, φJ |
| `check_perda_maxima` | 49–76 (28) | φL |
| `check_falha_nao_reportada` | 77–86 (10) | φ2 |
| `check_phi4_duracao_fases` | 87–125 (39) | φ4 |
| `check_transicoes_validas` | 126–156 (31) | φ6 online |
| `check_phi5_duracao_ciclo` | 157–209 (53) | φ5 |
| `check_phi6_sequencia_ativa` | 210–236 (27) | φ6S |
| harnesses | 41 a 113 cada (9 arquivos) | `phi2` 41 · `phi4_completude` 81 · `phi6` 84 · `phi5` 87 · `phi4_soundness` 93 · `perda` 94 · `janela` 103 · `naofinito` 113 · `transicoes` 113 |
| `diferencial.c` + `amostra_*.h` | 115 + 1.591 | amostras geradas por `gerar_amostra.py` |

O núcleo usa apenas `int` e `double`, sem biblioteca padrão (o release do ESBMC no Windows não traz os headers do
sistema): as asserções são `__ESBMC_assert`/`__ESBMC_assume` e as entradas simbólicas, `nondet_int()`/`nondet_double()`.

Resultado completo, tabela por propriedade e as 3 limitações formalmente documentadas no código C
(φ4 só sintético, interrupções do operador não detectáveis sem timestamp por fase, φ6 não estendida contra dado real) em
[`c/RELATORIO_FASE2.md`](c/RELATORIO_FASE2.md). Os demais arquivos (`scenarios.py`, `monitor.py`,
`main.py`, `config.py`, `validar_dados_reais.py`) continuam em Python e **não** foram
convertidos — só o núcleo `monitor_core`.

## Changelog

### v20 (em andamento) — melhorias a partir de Morse, Cordeiro, Nicole e Fischer (SoSyM 2013)

**Fase 0 — linha de base e proteção (concluída em 11/11/2026).** Nenhum resultado, código do núcleo ou harness mudou.
- **Linha de base v19** em `baseline/`: `confusao_v19.json` (TP 864 / FN 1 / FP 96 / TN 18.338; 19.703 ciclos lidos, 19.299 avaliados, 376 paradas do operador, 28 anomalias de rotulagem; SHA-256 do dump `dump_sintetico.sql`, das 7 saídas por ciclo e de 20 arquivos de código),
  `esbmc_v19.txt` (528 propriedades = 405 simbólicas + 123 diferenciais, 0 falhas, 2.688 s, ESBMC 8.5.0/Z3 4.13.3, log limpo de 05/11/2026), `mapa_codigo.md` (arquivos, funções e harnesses) e `linha_de_base.py` (gera e regrava o JSON).
- **Teste de regressão** `tests/test_regressao.py` (`python tests/test_regressao.py --sql <dump_sintetico.sql>`, ≈ 25 s): confere a matriz, a contagem de ciclos, φ9 calibrada, as 7 saídas por ciclo (inclui as 97 discordâncias), o log do ESBMC (528/0) e o hash do código.
  `RV_RODAR_ESBMC=1` reexecuta a suíte sem o passo 4a (≈ 16 min, `timeout` de 900 s por passo). Controle negativo feito: com a linha de base adulterada, o teste falha em 4 pontos.
- **Suíte ESBMC não reexecutada** na Fase 0 (a execução completa leva ≈ 45 min; o passo 4a sozinho, 29 min, passa do limite de 15 min). Vale o log de 05/11; o código está congelado por hash.
- **Números do contexto antigo (v8) substituídos pelos da v19:** 792/1/90/17.717 → 864/1/96/18.338; 18.996 → 19.703 ciclos; 368 → 376 paradas; 513 → 528 propriedades.
- **Pendência encontrada, não alterada:** `relatorio_validacao_real.md` desta pasta ainda traz os números do dump antigo (792/1/90/17.717), embora a seção "Atualização dos dados" diga que foi regenerado; o monitor, rodado agora, dá os números da v19.
- Cópia de segurança fora do projeto: `../rv_monitor_backup_v19/` (296 arquivos, conferida por hash). Sem repositório git e sem remoto.
**Fase 1 — catálogo formal das propriedades (concluída em 11/11/2026).** Nenhum resultado mudou (TP 864 / FN 1 / FP 96 / TN 18.338 e as 7 saídas por ciclo idênticas); a lógica das condições não foi tocada.
- **`propriedades.py`**: uma entrada por condição (φ1 a φ10S) com nome do código, nome do artigo, descrição, fórmula LTLf, classe, guarda, *bad prefix*, função em C e em Python, fonte dos parâmetros e contextos de avaliação (lote, sintético, online). Classes: φ1 a φ6 e φ10 = safety com guarda; φ7 = safety; φ8 e φ9 = resposta com prazo (safety); φ10S = sequência. Nenhuma é co-safety pura. A classificação é proposta dos autores, a validar com o orientador.
- **`docs/tabela_propriedades.md`**, gerada por `python gerar_tabela_propriedades.py` (`--confere` verifica se está em dia): tabela para o artigo (ID, fórmula, classe), mapa de nomes e funções, justificativa de φ8/φ9 serem safety e as proposições mutuamente exclusivas.
- **Relatórios com os dois nomes:** `validar_dados_reais.py` (legenda no relatório e `phi1 (φ5)` nas listagens de violação) e `main.py` (coluna "Prop (codigo / artigo)"). Em console sem φ (cp1252) o nome do artigo sai com "phi", por exemplo `phi1 (phi5)`: o primeiro é o nome do código e o segundo, o do artigo. Os CSVs e as 7 saídas protegidas **não** mudaram. Com o monitor sintético, 19 falhas injetadas e 19 detectadas, 0 falsos positivos, como antes.
- **Exclusão mútua (`at(p) ∧ at(q)`, p ≠ q):** vale por construção (o estado do registro é um só inteiro); o teste confere a codificação: `Phase` sem sinônimos e índices iguais aos `#define IDX_*` de `monitor_core.h`, e `plc_model.PASSOS` sem repetição com `IDX` bijetivo. `sai(p)` e `ent(q)` podem coincidir e não são exclusivas; `ent(p)` e `sai(p)` implicam `at(p)`.
- **Testes novos:** `tests/test_catalogo.py` (10 testes: coerência, README, funções em C e Python, nomes emitidos pelo monitor sintético e online, exclusão mútua, tabela em dia). Controles negativos feitos (6 adulterações, todas detectadas).
- **Regressão:** o hash de `validar_dados_reais.py` mudou de propósito e a linha de base foi regravada; só o campo `codigo_sha256` mudou (matriz, saídas por ciclo e ESBMC idênticos).
- `monta_suplemento.py` agora copia `propriedades.py`. O `suplemento/` já gerado não foi refeito.
**Fase 2 — veredito de 4 valores (B4) no monitor (concluída em 11/11/2026).** Nenhum resultado mudou: matriz TP 864 / FN 1 / FP 96 / TN 18.338 e as 7 saídas por ciclo idênticas; `monitor_core.py`, `c/monitor_core.c` e `c/monitor_core.h` **não foram alterados** (hash igual), então as 528 propriedades da suíte v19 continuam valendo.
- **Valores** (ordem ⊥ < ⊥p < ⊤p < ⊤; o veredito do ciclo é o mínimo das condições): `OK_DEF` ⊤ (satisfeito, não pode mais ser violado), `OK_PRES` ⊤p (ok até agora; continuaria ok se o estado se repetisse), `VIOL_PRES` ⊥p (se o estado se repetir será violado) e `VIOL_DEF` ⊥ (violação definitiva, *bad prefix*).
- **Código novo, só chama as funções antigas:** `veredito.py` (Python) e `c/veredito_b4.c/.h` (C). `veredito_parcial(estado_ciclo, prop)` usa as `check_*` existentes e aplica a regra da classe da condição (`propriedades.py`): safety (⊥ se violou, ⊤p em andamento, ⊤ no fim do ciclo `done`); safety com guarda (igual, e com a guarda falsa mantém o veredito anterior); resposta com prazo (⊥ se o prazo estourou, ⊥p se há resposta devida dentro do prazo, ⊤ quando o fim ocorreu no prazo). Um veredito definitivo nunca muda. φ10S (sequência fixa, só no monitor sintético) ficou fora desta fase. Tabela das regras em `docs/tabela_propriedades.md`, seção 7.
- **Provas ESBMC** (`bash c/rodar_b4.sh`, log em `c/resultado_b4.txt`; ESBMC 8.5.0/Z3, execução limpa de 11/11/2026): **438 propriedades, 0 falhas, 527 s.** Combinadores `harness_b4.c` (22: irrevogabilidade, cadeia de 3 passos, fim de ciclo conclusivo, equivalência com o veredito antigo, conjunção); sobre o traço `harness_b4_traco.c` (211: janela 30, perda 30, φ7 9, φ8 48, φ9 55, φ10 39); irrevogabilidade sobre o prefixo (73: janela 32 e φ10 41); diferencial Python × C `harness_b4_diferencial.c` com casos de `gerar_amostra_b4.py` (132). Cada passo com `timeout` de 900 s.
- **Não provado (TO, > 900 s, 4 configurações):** a irrevogabilidade **sobre o prefixo** de φ8 (B3.4) e de φ9 (B3.5) recalculando do zero. Fica coberta pelo veredito `anterior` guardado (provado em `harness_b4.c`) e por testes em Python, que não são prova.
- **Ciclos reais** (19.703; `resultados/b4/b4_lote.csv`, `resumo_b4_lote.txt`): os 19.327 ciclos completos (TP, FN, FP, TN e anomalias) terminam todos em ⊤ ou ⊥, com **0 divergências** de "⊥ ⇔ violação do código antigo" (TP 864 em ⊥, FN 1 em ⊤, FP 96 em ⊥, TN 18.338 em ⊤, anomalias 27 em ⊥ e 1 em ⊤). Os 376 ciclos de parada do operador, contados à parte, terminam 372 em ⊥ (violação já acusada) e 4 em ⊥p (φ9: o fim do ciclo não ocorreu); nenhum em ⊤p. No lote o B4 só reclassifica o resultado antigo, porque o banco não tem traço parcial; a evolução ao longo do ciclo só existe no online.
- **Online (simulador, sem comunicação com a máquina):** `linha_do_tempo_b4.py` mostra a evolução em texto e CSV (`resultados/b4/linha_do_tempo_*`). Nos 44 cenários dos dois circuitos, ⊥ coincide com a violação acusada pelo monitor online em 44 de 44; o nominal termina em ⊤ e a parada do operador em ⊤p. Durante um passo com prazo aberto o ciclo fica em ⊥p, por definição.
- **Testes:** `tests/test_veredito_b4.py` (21 testes); 7 defeitos injetados no `veredito.py`, todos detectados. A linha de base foi regravada: só mudou `codigo_sha256` (hash de `validar_dados_reais.py` e 6 arquivos novos).
- `monta_suplemento.py` copia os arquivos novos; o `suplemento/` já gerado não foi refeito.

**Fase 3 — guarda explícita, estilo `looking` (concluída em 11/11/2026).** Nenhum resultado mudou: matriz TP 864 / FN 1 / FP 96 / TN 18.338 e as 7 saídas por ciclo idênticas; `monitor_core.py`, `c/monitor_core.c`, `c/monitor_core.h` e `c/veredito_b4.*` **não foram alterados**, então as 528 propriedades da suíte v19 e as 438 do B4 continuam valendo.
- **Onde estava a regra antes:** não havia variável de guarda. STANDBY, TRANSIT e os passos sem prazo (P0, P10, P15, P42) tinham prazo `1e9` no vetor `t_max`; o atraso de publicação de 1 s era **somado ao prazo** (`t × 1,2 + 1`), não uma janela com a checagem desligada; φ9 excluía STANDBY/TRANSIT porque o relógio só começa em `ent(P20)`; janelas e perdas já eram guardadas por `at(p)`, mas só no veredito B4.
- **Código novo, só chama as funções antigas:** `guarda.py` e `c/guarda.c/.h`. `guarda_ativa(estado)` = `guarda_prazo` ∧ `guarda_publicacao`: vale 0 em passo sem prazo (limite finito ≥ 10⁹ s) e na janela de publicação (tempo no passo < Δ = 1 s). Condições reescritas como `G(guarda → condição)`: `check_phi8_guardado` (φ8, `phi4`), `check_phi9_guardado` (φ9, `phi5`, guarda `ent(P20)`), `check_janela_guardada` e `check_perda_guardada` (guarda `at(p)`). A guarda é calculada do **prazo**, não do índice, porque STANDBY/TRANSIT têm índices diferentes nos espaços de 13 fases e de 22 passos. `online_monitor.py` e `monitor.py` agora chamam as versões guardadas de janela, perda, φ8 e φ9 (online com Δ = 1 s, lote/sintético com Δ = 0); φ7 não tem guarda e φ10 ficou como está (a guarda n ≥ 2 só existe no B4). O lote em `validar_dados_reais.py` não passa por `monitor.py` e não foi tocado.
- **A janela de 1 s não muda resultado:** o +Δ continua somado ao prazo, e como todo prazo é ≥ Δ, um passo dentro da janela nunca estoura. A janela explicita de onde vem o +1 s e a prova mostra que ele é coerente com a guarda. Mover o Δ do prazo para a guarda (relógio só depois de Δ) daria o mesmo resultado em teoria, mas não bit a bit em ponto flutuante; por isso não foi feito.
- **Provas ESBMC** (`bash c/rodar_guarda.sh`, log em `c/resultado_guarda.txt`; execução limpa de 11/11/2026): **158 propriedades, 0 falhas, 67 s.** G1 guardas puras (8); G2 janela e perda (31): guarda desligada não acusa e o resultado é igual ao do núcleo; G3 φ8 em uma posição (36): posição dispensada → o **núcleo** não acusa; G4 φ8 no traço (44): `check_phi8_guardado` == `check_phi4_duracao_fases` em todos os campos; G5 φ9 (39): sem `ent(P20)` não acusa e o resultado é igual ao do núcleo. Estados, tempos e limites são livres (inclusive NaN, infinito e estado inválido), com as precondições P1–P4 do cabeçalho de `c/harness_guarda.c` (atraso ≥ 0; prazo ≥ atraso; duração ≤ 10⁹ s; tempos finitos em ±10¹⁰⁰ s, o mesmo tipo de faixa que as provas 4a/4b já usam). Controle negativo: janela alargada em 5 s e "passo que nunca saiu" dispensado → G3 e G4 falham nos dois.
- **O que a guarda não esconde (achado):** entrada anormal em passo sem prazo continua acusada pelo núcleo e pelo guardado: tempo NaN/infinito, estado inválido e passo que **nunca saiu** (sentinela −1). Em STANDBY isso é um canto do núcleo antigo (um STANDBY sem saída é acusado, embora não tenha prazo); foi preservado para não mudar resultado. Também fica fora das provas um passo com duração > 10⁹ s (31 anos), que o núcleo antigo acusaria e o guardado trata como sem prazo.
- **Testes:** `tests/test_guarda.py` (13 testes: guardas puras, vetores reais de `config_receita13.json` e `plc_model.vetor_t_max`, equivalência em dezenas de milhares de traços aleatórios, cantos documentados, fiação). Suíte inteira com o dump real: 65 passaram, 1 pulado (reexecução opcional do ESBMC). Catálogo: campo `guarda` de φ1 a φ6, φ8 e φ9 atualizado e `docs/tabela_propriedades.md` ganhou a seção 8.
- **Linha de base:** regravada, só `codigo_sha256` mudou (`monitor.py`, `online_monitor.py` e 4 arquivos novos). Python × C da guarda não tem diferencial próprio: cada lado é provado/testado igual ao seu núcleo, e os dois núcleos já são conferidos entre si (suíte v19).
- `monta_suplemento.py` copia os arquivos novos; o `suplemento/` já gerado não foi refeito.
**Fase 4 — testes de mutação, defeitos injetados (concluída em 11/11/2026).** Nenhum resultado mudou e `c/` **não foi alterado** (SHA-256 igual antes e depois da rodada; cada mutante roda numa cópia temporária).
- **`mutantes/rodar_mutantes.py`** (`python mutantes/rodar_mutantes.py --esbmc <esbmc.exe> --workers 3 --timeout 900`; `--so M1,M4`; `--sem-controle`): 14 mutantes de uma alteração cada, a prova ESBMC relevante com `timeout` de 900 s (regra 7) e um controle por configuração de prova no código original (todos passaram). `mutantes/gerar_tabela_mutantes.py` gera **`docs/tabela_mutantes.md`** (Mutante | Descrição | Propriedade que detectou | Tempo | Resultado); saída bruta em `mutantes/resultados_mutantes.json`.
- **Resultado da primeira rodada:** **12 de 14 mortos**, 1 sobreviveu (M5c, equivalente em comportamento) e 1 TO (M4). **Depois das duas provas novas (abaixo), 14 de 14 mortos** (`mutantes/resultados_mutantes_fase4.json`, coluna "depois" da tabela). Mortos: fronteira de perda (M1) e de janela (M1b), NaN aceito em janela e perda (M2, M2b), aresta inválida em φ10 (M3), guarda de φ8 invertida (M5) e sem efeito (M5b), ordem de dois passos em φ10S (M6) e os quatro defeitos do B4 (M7 a M7d: irrevogabilidade, ⊥p × ⊤p, guarda falsa, conjunção).
- **Lacuna real (M4, +1 s no prazo de φ8):** a prova de completude (4b) leva 162 s no original, mas estourou 900 s com o defeito (TO), e o diferencial Python × C de φ8 **passa com o defeito** (3 min 25 s; a amostra não tem duração entre o prazo e o prazo + 1 s). Dentro do limite de 900 s nenhuma prova reprovava um prazo 1 s mais frouxo. **Fechada** com `c/harness_phi8_fronteira.c` ("violado ⇔ duração > limite"): passa no original (15 propriedades) e mata o M4 em 3 s.
- **M5c (guarda de φ9 sempre ligada):** equivalente em comportamento, porque o núcleo já devolve "não avaliável" sem P20; a prova G5 só exige "guarda = 0 ⇒ não acusa", que fica vazia. **Fechada** com `c/harness_guarda_phi9_def.c` ("`guarda_phi9` == ent(P20)"): passa no original (10 propriedades) e mata o M5c em 1 s.
- Complementa a mutação automática da v19 (211 mutantes, 190 mortos); esta lista cobre também a guarda e o B4. M3 muta o verificador de arestas; uma aresta errada nos **dados** de `plc_model.py` é coberta por testes em Python, não por ESBMC.
- **Provas novas** (`bash c/rodar_fase4.sh`, log em `c/resultado_fase4.txt`): **25 propriedades, 0 falhas, 4 s**, em suíte à parte; a suíte v19 (528), o B4 (438) e a guarda (158) não foram alteradas. Total de provas ESBMC do projeto: 528 + 438 + 158 + 25 = 1.149 (B3.4/B3.5 em TO, documentados).
- `monta_suplemento.py` copia as provas novas, mas não `mutantes/`; o `suplemento/` já gerado não foi refeito.

**Fase 5 — varredura do limite k (concluída em 11/11/2026).** Nenhum resultado mudou e `c/` não foi alterado: o `varredura_k.py` copia cada harness para uma pasta temporária e troca a linha `#define MAX_N` (e `MAX_E` em φ10), com `--unwind` ajustado.
- **Como repetir:** `python varredura_k.py --esbmc <esbmc.exe> --workers 3 --timeout 900 --mem-gb 4` (≈ 32 min; `--so`, `--ks`, `--merge`, `--so-doc`). Saídas: `resultados/varredura_k.csv` (56 linhas: k, `--unwind`, tempo, memória de pico por `psutil`, resultado OK/falha/TO/MO), `docs/tabela_varredura_k.md` e o gráfico `docs/varredura_k_tempo.png` (tempo e memória × k). Nos k que coincidem com a suíte (janela 8, perda 8, φ9 8, φ10S 12, φ10 6, φ8 completude 8) o número de propriedades é igual ao da suíte (37, 38, 65, 35, 72, 43).
- **Resultado (um representante por classe, k de 2 a 22, timeout de 900 s):** janela, perda, φ9 e φ10S terminam em k = 22 (524 s, 64 s, 222 s e 247 s), ou seja, valem para o ciclo inteiro de 22 passos. **φ10 chega a k = 16 (619 s) e estoura em k = 22 (TO); φ8 (completude) chega a k = 12 (318 s) e estoura em k = 16 (TO).** O veredito B4 de φ8 e φ9 foi até k = 8 (130 s e 23 s). **Memória de pico ≤ 715 MB:** nenhuma prova chegou a MO; o gargalo é o tempo. Os tempos de φ8 não são regulares (237 s em k = 4 e 212 s em k = 8) e as provas rodaram 3 em paralelo (φ10 em k = 16 e 22 rodou isolada).
- **Mutantes em função de k:** M1 (fronteira de perda) é morto desde k = 1; **M3 (aresta inválida em φ10) sobrevive com k = 1** (um registro não tem par de passos) e é morto de k = 2 a 12. O bad prefix de cada condição fixa o k mínimo que a enxerga.
- **Ligação com a k-indução** (parágrafo completo em `docs/tabela_varredura_k.md`, seção 4): os harnesses com limite fixo concluem na k-indução em k = MAX_N + 1, prova por esgotamento do desdobramento; a completude de φ8, com índice simbólico, não concluiu em 1.800 s e é a primeira a estourar o timeout em BMC. É o mesmo tipo de limite do caso `buflim` do artigo de Morse et al., com a diferença de que aqui esgota o tempo, não a memória. Esta fase não reexecutou a k-indução.
- Fora da varredura: φ8 soundness (29 min em k = 8 no original) e φ7 (sem traço, k não se aplica). `monta_suplemento.py` copia `varredura_k.py`; o `suplemento/` já gerado não foi refeito.
**Fase 6 — liveness no modelo do CLP (concluída em 11/11/2026; os números deste bloco foram substituídos pela revisão de 12 e 13/11/2026, mais abaixo).** Nenhum resultado mudou; `monitor_core.*`, `veredito_b4.*` e `guarda.*` não foram alterados. Tudo é arquivo novo.
- **Propriedade:** `G( INÍCIO → F( FIM ∨ ALARME ) )` (INÍCIO = P20, FIM = P110, ALARME = falha de processo): todo ciclo iniciado termina ou alarma, sem prazo em segundos (a φ9 é a versão com prazo).
- **Modelo e monitor:** `c/modelo_clp.c` (22 passos, 33 arestas, timers em scans, entradas livres, um scan por iteração, desenrolado até k) e `c/monitor_buchi.c` (autômato de Büchi da negação, sequencial, sem pthreads; tabelas `stutter-accept`, `bad-prefix` e `good-prefix` pré-calculadas). `c/clp_grafo.h` e `c/buchi_tabelas.h` são **gerados** por `python gerar_liveness_clp.py` a partir de `plc_model.py` e `liveness_clp.py` (`--confere` verifica). Espelho em Python: `liveness_clp.py`.
- **Autômato de Büchi da negação gerado pelo Spot 2.16.3** (v32; `buchi_spot/gera_buchi_spot.py`, comando `ltl2tgba -B`); as 4 tabelas também são calculadas pelo Spot (universal exata, por complemento). Provas de equivalência (negação, ¬φ, autômato à mão da v31, interseção com φ vazia), versões e hashes em `buchi_spot/buchi_spot.json` e `buchi_spot/evidencias/`. O autômato à mão da v31 fica como oráculo em `tests/test_buchi_spot.py`; `tests/test_liveness_clp.py` o confere contra um avaliador LTL independente. ESBMC 8.5.0 tem `--ltl` nativo (4 desfechos, monitor como thread); não foi usado.
- **Como repetir:** `python rodar_liveness.py --esbmc <esbmc.exe> --workers 3 --timeout 900` (≈ 12 min; `--so-doc` só regenera a tabela). Saídas: `resultados/liveness_clp.csv` (69 execuções), `docs/tabela_liveness_clp.md` (com a interpretação), `docs/liveness_oscilacao.png`.
- **Resultado:** 69 de 69 execuções do ESBMC iguais ao espelho em Python. **Oscilação ⊤p/⊥p** (seção 5.3 do artigo): ⊤p até k = 2, ⊥p de 3 a 14, ⊤p de 15 a 22, ⊥p a partir de 23; nunca ⊤ nem ⊥ (as tabelas de bad e good prefix são zero). Provas no original (premissa F1) passam em k = 4, 8, 12, 16 e 20 (k = 20: 565 s).
- **Mutantes (retirar `timeout → alarme` de um passo):** os 8 passos de condição, **8 de 8 mortos** pela propriedade A1 (ciclo aberto e passo além do prazo), cada um no k previsto pela busca em largura do espelho (passa em k − 1, falha em k; P72 em k = 12). No cenário "liberação em P72 nunca chega", o original alarma e volta a ⊤p; o mutante fica em ⊥p para sempre.
- **Achado:** **P42 não tem timeout no CLP.** Sem a premissa F1 (liberação do vácuo em até 3 scans) o próprio original viola a A1 em k = 10. F1 é premissa de ambiente, não resultado provado. A exploração exata do espaço de estados (561 estados) confirma sem limite de k: original com F1 sem laço de ciclo aberto, 8 mutantes e original sem F1 com laço.
- **Limites:** modelo abstrato (condições livres, 1 scan = 5 s, circuito frontal); A1 é a forma limitada da vivacidade; só Z3 está compilado no ESBMC 8.5.0 desta máquina. Desempenho: trocar tabelas `const` indexadas por passo simbólico por constantes por caso reduziu k = 6 de 125 s para 6,5 s.
- Linha de base regravada (6 arquivos de código novos). `monta_suplemento.py` copia os arquivos novos; o `suplemento/` já gerado não foi refeito.

**Fase 6, revisão (12 e 13/11/2026) — modelo do CLP conferido contra o programa do CLP em C do fabricante.** Nenhum resultado oficial mudou (TP 864 / FN 1 / FP 96 / TN 18.338; `monitor_core.*` não foi alterado); mudou o **modelo de liveness** (`plc_model.py`, `liveness_clp.py`, `c/modelo_clp.c`) e, por consequência, os números da Fase 6, que são novos da v20 (substituem os do bloco anterior).
- **Fonte nova:** a tradução automática do programa do CLP para C (pacote `plc_pc25a01_sim`, fabricante, 11/11/2026; uso e divulgação acadêmica autorizados, registro escrito a guardar). Cópia em `Entrega_v20/05_Dados/programa_clp_em_C_fabricante/`. É uma tradução, não o CLP: ordem das networks diferente da real em 9 blocos, DBs com valor inicial 0, planta simplificada.
- **Ferramentas novas:** `extrai_grafo_clp_c.py` (grafo de transições do `blocks.c`), `analisa_passos_clp_c.py` (condição de cada ação por passo), `simulador_clp_para_passos.py` (log do simulador → passos → monitor online), `confronta_programa_pdf_monitor.py` (programa × PDF × monitor → `docs/confronto_programa_pdf_monitor.md`) e `conformidade/` (teste diferencial; abaixo).
- **Confronto programa × PDF × monitor:** 51 arestas nas três fontes (33 nominais e de desvio + 18 de emergência); só no programa e no PDF: 0→0, 105→40, 105→110 e 132→135 (passos que o CLP nunca ativa). Códigos de falha do programa = PDF. Timers coerentes.
- **Correções no modelo (4 achados):** (1) emergência (`MAQUINA_OK = 0`) leva de **qualquer** passo ao P0 (18 arestas novas); (2) **P72** é um atraso fixo de 10 s que avança ao P80 sem alarme (o código 43 é do botão de parada, não de timeout); (3) **código 43** (BPC1 em P42/P72) entrou em `CODIGOS_INTERRUPCAO_OPERADOR`; (4) **P120** espera a confirmação do operador depois do timer: passou a ser **sem prazo no φ8** (decisão do usuário em 12/11/2026; antes 7 s; não mudou nenhum resultado no dump de 04/11). Oito dos 22 passos tinham classe de timer diferente da do programa; hoje 0.
- **Classes de passo** (`liveness_clp.py`, `TIPO`): teste cronometrado (P20, P30, P40, P50, P60, P70, P85, P90), condição com timeout (P80), atraso fixo (P72, P100, P110, P130, P135), timer e confirmação do operador (P120), sem timer (P0, P10, P15, P42). Candidatos a mutante: **9** (antes 7 ou 8).
- **Números novos da liveness:** modelo com 1.328 estados alcançáveis (antes 561); com F1, sem laço de ciclo aberto; 9 mutantes com laço no próprio passo e mortos no K previsto (P20 5, P30 6, P40 7, P50 20, P60 21, P70 22, P85 26, P90 27, P80 33); sem F1, viola A1 em k = 11 (antes 10); oscilação ⊤p/⊥p do ciclo nominal: ⊥p de k = 3 a 28, ⊤p de 29 a 36, ⊥p de novo desde 37 (o P50 espera os 60 s do teste). `tests/test_liveness_clp.py`: 30 testes. Suíte inteira com o dump: 95 passaram, 1 pulado. Linha de base regravada (só `codigo_sha256`).
- **Teste de conformidade** (`conformidade/`; `docs/conformidade_programa_modelo.md`; `resultados/conformidade_clp.csv`): o programa em C (cabeçote A0) roda em contêiner sem rede com estímulos aleatórios adaptativos (`rand_driver.inc`: sensores OK/abaixo/acima da faixa, BIC1, BPC1, emergência, vazão parada; receita aleatória por semente; perfis "caos" e "cobertura"). Cada troca de passo é conferida contra o modelo (aresta, destino, alarme, tempo). Direção: **traços do programa ⊆ modelo**. **64 rodadas, 8,1 h simuladas, 4.654 trocas, 0 divergências, 43 das 51 arestas exercitadas.** Uma divergência real foi achada e corrigida (P80 com vazão parada e faixa baixa segue ao P85 **com** falha 80). Abstrações documentadas: P120 (qualquer botão confirma depois do timer; BIC1 com reprovado volta ao P15 e o P130 vence quando os dois disparam), P40 com falha de faixa baixa (P100 ou P110 conforme a pressão), P20 (timer só conta com a liberação da BlueBox/ABS). O verificador foi ajustado em 3 rodadas (botão aplicado no passo seguinte por causa do debounce, P120, P40); cada ajuste está justificado pelo código do programa.
- **Como repetir a conformidade:** `python conformidade/gera_scripts.py 40 600` e `python conformidade/gera_scripts.py 24 900 conformidade/scripts cobertura`; `conformidade/rodar_conformidade.sh` no contêiner (`esbmc-gcc:24.04`, `--network none`; variáveis `W`, `K`, `PAT`); `python conformidade/analisa_conformidade.py --logs resultados/conformidade_logs`.

**Fase 7 — dois solvers na mesma versão do ESBMC (12 e 13/11/2026).** Antes, a máquina tinha só o ESBMC 8.5.0 de Windows, que traz só o Z3; a v19 e a Fase 6 foram feitas assim.
- **Ambiente:** ESBMC 8.5.0 Linux (mesma versão) em contêineres Docker Ubuntu 24.04 (`esbmc_linux_v8.5/run/`: `campanha.sh`, `campanha_py.sh`, `isola_memoria.sh`), com **Z3 4.13.3** e **Bitwuzla 0.9.0**, mesmos arquivos de `c/`, limite de 900 s por execução. Resultados em `resultados/solvers/<solver>/`.
- **Comparação** (`python comparar_solvers.py` → `docs/resultado_solvers.md`): TO, MO e "sem resposta" são inconclusivos; discordância seria um solver provar e o outro refutar. **0 discordâncias.** Suítes: Z3 31 de 34 seções OK (3 TO: B3.4, B3.5, B4.4); Bitwuzla 29 de 34 (4b, 5, B3.4 e B3.5 encerraram sem veredito; **isolados com 12 GB de limite, os 4 foram mortos pelo kernel por falta de memória, pico de 12,25 GB, em 142 a 222 s: MO confirmado**; B4.4 é TO nos dois solvers). Liveness (69 execuções): Bitwuzla 69 de 69 em 2.468 s; Z3 66 de 69, com 3 TO (k = 20 da prova original e P80 em k = 32 e 33), 8.300 s. Mutantes do monitor: Z3 12 de 14 mortos + M4 em TO + M5c sobrevivente; Bitwuzla 13 de 14 + M5c; Fase 4: 2 de 2 nos dois. Varredura de k (54 pontos): Z3 43 OK, 9 falhas esperadas, 2 TO; Bitwuzla usou 3 a 4 GB onde o Z3 usou 140 a 600 MB (14 pontos MO/ERRO).
- **Leitura:** os solvers se complementam. O Bitwuzla é mais rápido na maioria e resolve o liveness em que o Z3 estoura, mas esgota a memória nas provas de φ4 (completude), φ5 e na irrevogabilidade de φ8/φ9; o Z3 resolve as de φ4/φ5 e estoura em B3.4/B3.5 e na prova de k = 20.
- `comparar_solvers.py` lê os logs das campanhas; o gráfico da varredura de k não é gerado no contêiner (sem `matplotlib`): o CSV é gravado e a figura é feita no Windows.
