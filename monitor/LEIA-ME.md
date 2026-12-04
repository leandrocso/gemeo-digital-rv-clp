# Suplemento anônimo — monitor de runtime verification e núcleo verificado

Este diretório reúne **os scripts, o núcleo em C com os harnesses do ESBMC e os testes** do artigo, **sem nenhum dado real**: sem o banco da máquina, sem
operadores, sem turnos, sem nome da empresa operadora ou de fornecedores. Os dados usados aqui são **sintéticos** e inventados
(`gerar_dados_sinteticos.py`); eles servem para exercitar o código, **não** para estimar nada sobre a máquina. Os números do artigo vêm do banco real,
que não é distribuído; os scripts rodam sobre ele com o mesmo comando, trocando só o caminho do `--sql`.

## Versões usadas

| componente | versão |
|---|---|
| Python | 3.14.4 (os scripts usam só a biblioteca padrão, exceto os da lista abaixo) |
| numpy / scipy / hypothesis / pytest / pymupdf | 2.5.4 / 1.18.1 / 6.170.14 / 9.2.0 / 2.1 (`requirements-dev.txt`; versões mais novas devem servir) |
| ESBMC (prova BMC, `c/rodar_verificacao.sh`) | 8.5.0, 64 bits, Windows; solucionador Z3 4.13.3 |
| ESBMC (k-indução, `c/resultado_kinducao.txt`) | 8.6.0, Linux, solucionador Bitwuzla |
| compiladores do núcleo em C (testes e sanitizers) | clang (LLVM) e MSVC Build Tools no Windows |

## Reprodução do zero (sem dados reais)

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt      # Linux/macOS: .venv/bin/python
.venv/Scripts/python verifica_suplemento.py                      # ~40 s; --rapido pula o pytest
```

`verifica_suplemento.py` gera `dump_sintetico.sql` e roda, em ordem: `main.py`, `main_online.py`, `testa_naofinito.py`, `validar_dados_reais.py`
(receitas A = 13 e B = 39), `validar_modelo_clp.py`, `baseline_limiares.py`, `baseline_estat.py` (SPC robusto, McNemar exato, bootstrap por bloco),
`investiga_residuos_p50.py`, `analise_por_receita.py`, `amostra_auditoria.py`, `concordancia_auditoria.py --autoteste` e `pytest tests/`. Imprime um quadro
PASSOU/FALHOU e sai com código 1 se algo falhar. As saídas dos relatórios vão para `resultados/` (criado na execução).

Rodar um passo isolado:

```bash
python gerar_dados_sinteticos.py --saida dump_sintetico.sql --ciclos 2500 --semente 20261105
python validar_dados_reais.py --sql dump_sintetico.sql --id-receita 13
python baseline_estat.py --sql dump_sintetico.sql --id-receita 13
```

## Prova formal com o ESBMC

```bash
export ESBMC=/caminho/para/esbmc          # ou deixe o esbmc no PATH
bash c/rodar_verificacao.sh               # 10 passos, 528 propriedades, 0 falhas esperadas (ver c/resultado_verificacao.txt)
python mutacao.py --workers 6 --timeout 240 --rotulo _suplemento      # mutação automática (180 mutantes do núcleo + 31 de φ8 com --so-phi4)
python consolida_mutacao.py                                           # consolidação por função (precisa dos CSV das campanhas)
```

O ESBMC **não** acompanha o suplemento. Os tempos variam muito com a carga da máquina: dedicada, a suíte inteira leva dezenas de minutos, e os passos 1 e 4a
(diferencial e soundness de φ8) dominam.

## O que **não** está aqui, e por quê

- O dump do banco, os resultados derivados dele (`resultados/` do trabalho original), a listagem do CLP em PDF:
  são dados da empresa operadora.
- As planilhas de auditoria humana preenchidas (a amostra real não é distribuída; `amostra_auditoria.py` gera uma amostra a partir de qualquer dump
  no mesmo formato, e `concordancia_auditoria.py` calcula o kappa de Cohen entre dois avaliadores).
- Binários (`.dll`, `.lib`, `.pdb`) e o executável do ESBMC.

## Notas honestas sobre o que foi alterado para o anonimato

- Nomes da empresa, do fabricante, do projeto do CLP, da disciplina e dos autores foram removidos ou trocados por termos genéricos (`receita B`,
  `fabricante`, `PROJ_CLP`…) em **comentários, textos e nomes de variáveis de ambiente** (`RV_…` virou `RV_…`). Uma varredura automática
  (`monta_suplemento.py`) falha se qualquer termo proibido sobrar em qualquer arquivo.
- Por causa disso, **os arquivos de `c/` não têm o mesmo hash dos que foram provados** no trabalho original: a diferença é só em comentários. O código
  executável de `c/monitor_core.c` e `c/monitor_core.h` é o mesmo.
- `config_receita13.json` contém os limites da receita "Recipe A" do artigo (Tabela I); são parâmetros de processo da operadora, já publicados no artigo, mas
  conferir a autorização antes de distribuir o suplemento fora da revisão.
- Nos dados sintéticos as taxas de falha e as distribuições são inventadas: **nenhum número do artigo pode ser reproduzido com eles**, apenas o
  comportamento dos scripts (formatos, ausência de erro, invariantes testados por `pytest`).
