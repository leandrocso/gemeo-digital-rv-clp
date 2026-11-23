# -*- coding: utf-8 -*-
"""compara_variantes.py -- junta resultados/*/_resumo.json numa tabela (comparacao_variantes.md). Sem parametros."""
import glob
import json
import os

R25 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDEM = ["v23_reproducao", "p40_condicional", "inativos_1s", "p40_condicional_inativos_1s", "p40_sem_prazo_inativos_1s",
         "watchdog_v23", "watchdog_corrigido"]
rs = {}
for f in glob.glob(os.path.join(R25, "resultados", "*", "_resumo.json")):
    r = json.load(open(f, encoding="utf-8"))
    rs[r["variante"]] = r
nomes = [n for n in ORDEM if n in rs] + sorted(n for n in rs if n not in ORDEM)
L = ["# Injecao de falhas v25 -- comparacao das variantes do monitor (config 'rodada')", "",
     "Mesmos logs da campanha v23 (50 mutantes + original, 6 scripts); so o monitor muda. Gerado por compara_variantes.py.", "",
     "| variante | detectados / nao equivalentes | especificos | alarmes no original | ciclos do original com alarme | alarmes por propriedade |",
     "|---|---|---|---|---|---|"]
for n in nomes:
    r = rs[n]["rodada"]
    pp = ", ".join(f"{k}: {v}" for k, v in sorted(r["alarmes_original_por_prop"].items())) or "nenhum"
    L.append(f"| {n} | {r['detectados']} / {r['nao_equivalentes']} | {r['especificos']} | {r['alarmes_original']} | "
             f"{r['ciclos_original_com_alarme']} de {r['ciclos_original']} | {pp} |")
L += ["", "Esperado em v23_reproducao (resumo.md da v23): 31 detectados de 40 nao equivalentes, 14 especificos, 17 alarmes em 11 de 66 ciclos.",
      "Se v23_reproducao nao bater, NAO use as outras linhas: avise antes de mexer no artigo."]
open(os.path.join(R25, "comparacao_variantes.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
