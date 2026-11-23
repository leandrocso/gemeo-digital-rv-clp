# Hold-out da conformidade programa × modelo (parecer v24)

**Por quê:** o verificador de conformidade foi ajustado em três rodadas sobre os mesmos 64 scripts da v20, com sementes de 1001 a 1040.
O revisor pede para medi-lo em scripts que ele nunca viu.

**Como:**
- **Scripts novos:** o mesmo gerador, com sementes `5000+n`. São 20 scripts "caos" de 600 s e 12 de "cobertura" de 900 s, metade do conjunto da v20. O tamanho é proposta minha; mude com `NCONF=` e `NCOB=`.
- **Verificador congelado:** `CONGELADO.sha256` tem o SHA-256 de `analisa_conformidade.py`, `liveness_clp.py`, `plc_model.py` e `online_monitor.py`, gravado em 22/11/2026.
  O script confere os hashes antes e depois de rodar. Se algum arquivo mudou, ele para.
- **Mesmo ambiente da v20:** Docker `esbmc-gcc:24.04`, `--network none`, pacote `plc_pc25a01_sim` montado só para leitura.

**Como rodar (Git Bash, com o Docker Desktop aberto):** `bash rodar_holdout.sh`. Com menos núcleos, use `P=4 bash rodar_holdout.sh`.

**Tempo estimado:** de 30 a 60 minutos de parede com 8 contêineres.
- A conta vem da injeção v23: 306 execuções de script em cerca de 3 h 50 min com 8 contêineres, ou uns 6 min por script em cada contêiner.
- Não foi medido para este conjunto. O tempo real fica em `logs/_tempo.txt`.

**Não deixe o PC suspender durante a execução.** Na v23, uma suspensão invalidou 11 mutantes.

**Saída:** `conformidade_holdout_v25.md` e `.csv`, no mesmo formato da Tabela IX.
Para o artigo, o número que importa é quantas divergências aparecem com o verificador congelado. Se aparecer alguma, ela entra como resultado e não é corrigida no verificador.
