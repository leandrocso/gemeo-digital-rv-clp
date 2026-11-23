#!/bin/bash
# D4 (parecer v24): reanalise OFFLINE da injecao de falhas v23 com o monitor corrigido. Sem Docker, sem rede.
# Rodar no Git Bash a partir desta pasta:   bash rodar_v25.sh
# Tempo esperado: poucos minutos por variante (so Python; os logs dos mutantes ja existem em ../injecao_falhas_v23/logs).
set -e
cd "$(dirname "$0")"
PY=${PY:-python}
A="$PY -X utf8 -I ferramentas/analisa_injecao_v25.py"   # -X utf8: o console do Windows (cp1252) nao imprime φ
# 1) reproduz a v23 (precisa dar 31 / 14 / 17 alarmes em 11 de 66 ciclos; se nao der, pare e avise)
$A --variante v23_reproducao
# 2) correcao de P40 (sem prazo so no aborto com falha, regra do verificador de conformidade)
$A --variante p40_condicional --p40 condicional
# 3) passos desabilitados vistos por menos de 1 s (ATRASO_PUBLICACAO_S) saem do traco
$A --variante inativos_1s --min-visivel-inativos 1.0
# 4) as duas correcoes juntas (candidata ao artigo)
$A --variante p40_condicional_inativos_1s --p40 condicional --min-visivel-inativos 1.0
# 5) sensibilidade: P40 sem prazo nenhum
$A --variante p40_sem_prazo_inativos_1s --p40 sem_prazo --min-visivel-inativos 1.0
# 6) baseline watchdog (so o temporizador por passo, phi8), antes e depois da correcao
$A --variante watchdog_v23 --props phi4
$A --variante watchdog_corrigido --props phi4 --p40 condicional --min-visivel-inativos 1.0
$PY -X utf8 -I ferramentas/compara_variantes.py
echo "pronto: comparacao_variantes.md"
