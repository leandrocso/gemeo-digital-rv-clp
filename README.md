# Do programa do CLP ao monitor em tempo de execução: artefatos

Este repositório traz os artefatos do artigo sobre o gêmeo digital e a *runtime verification* (RV) de uma máquina industrial de enchimento e sangria de fluido de freio. Ele contém o monitor, o núcleo verificado em C com os harnesses do ESBMC, os scripts de avaliação, o verificador de conformidade, as campanhas de injeção de falhas e de hold-out, e as sementes. Os dados usados aqui são **sintéticos**.

## O que não está aqui

- **Os dados de produção**, isto é, o banco da máquina e os resultados derivados dele. Eles pertencem à empresa operadora.
- **A tradução do programa do CLP para C** (o `blocks.c` e o runtime `plc_rt.*`), que pertence ao fabricante, assim como os 50 mutantes gerados a partir dela.
- O executável do ESBMC e os binários compilados.

- As partes das campanhas que embutem trechos dessa tradução: o gerador de mutantes (`gera_mutantes.py`), o driver de estímulos (`rand_driver.inc`) e o programa principal do teste de conformidade (`main_conf.c`).

Por isso, as pastas `campanhas/` documentam o *procedimento* e trazem os resultados agregados. Para executá-las é preciso o pacote de tradução do fabricante, que não é distribuído aqui. Os números do artigo vêm dos dados reais, e os scripts rodam sobre eles com o mesmo comando, trocando só o caminho do `--sql`.

## Estrutura

| pasta | conteúdo |
|---|---|
| `monitor/` | monitor em Python (lote e online), núcleo em C (`c/monitor_core.*`, `veredito_b4.*`, `guarda.*`, `modelo_clp.c`), harnesses e scripts do ESBMC (`c/rodar_*.sh`), logs das provas (`c/resultado_*.txt`), mutação do núcleo, linha de base estatística, testes (`tests/`) e gerador de dados sintéticos. Guia: `monitor/LEIA-ME.md`; histórico de versões: `monitor/README.md`. |
| `campanhas/conformidade_v20/` | teste diferencial entre o programa e o modelo: gerador de scripts com sementes (`gera_scripts.py`, `scripts/`) e analisador (`analisa_conformidade.py`). |
| `campanhas/conformidade_holdout_v25/` | hold-out com sementes novas (`5000+n`) e o verificador congelado por SHA-256 (`CONGELADO.sha256`), mais o resultado (`conformidade_holdout_v25.md/.csv`). |
| `campanhas/injecao_falhas_v23/` | análise e resumo dos 50 mutantes (operadores A–E: `resumo.md`, `resultado_por_mutante.csv`). |
| `campanhas/injecao_falhas_v25/` | variantes da análise da injeção de falhas e a comparação entre elas. |
| `ambiente/` | Dockerfiles e scripts das campanhas em contêiner, além das versões do ESBMC e dos solucionadores (`ESBMC_VERSOES.txt`). |

## Reprodução rápida (sem dados reais)

```bash
cd monitor
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt      # Linux/macOS: .venv/bin/python
.venv/Scripts/python verifica_suplemento.py                      # ~1 min; gera os dados sintéticos e roda tudo, inclusive o pytest
```

Prova formal (precisa do ESBMC 8.5.0 no `PATH` ou em `$ESBMC`):

```bash
cd monitor
bash c/rodar_verificacao.sh     # suíte principal: 528 propriedades, 0 falhas esperadas
bash c/rodar_b4.sh              # veredito em três valores (B4)
bash c/rodar_guarda.sh          # guarda de entrada
```

## Nota sobre a higienização

Os arquivos foram copiados do trabalho original por `monitor/monta_suplemento.py`. Esse script troca nomes de empresas e de fornecedor e caminhos locais por termos neutros, e falha se sobrar algum termo proibido. As trocas mudaram só comentários. Por isso, os SHA-256 de sete arquivos em `monitor/baseline/confusao_v19.json` foram regravados (veja o campo `_nota_publicacao`). O núcleo em C mantém o hash original.
