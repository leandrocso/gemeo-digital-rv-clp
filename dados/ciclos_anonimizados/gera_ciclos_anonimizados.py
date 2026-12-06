"""H3 (revisão LC, 06/12/2026): gera os ciclos ANONIMIZADOS das Receitas A e B a partir do dump.
Roda só no PC. Saída sem identificadores (ID_RESULTADO, ID_PROCESSO, ID_PARAMETRO), sem datas e sem
nomes; a revisão vira um índice 1..n por receita, na ordem da primeira aparição; o ciclo vira um índice
cronológico por receita. Uso: python3 gera_ciclos_anonimizados.py <dump.sql> <codigo V32> <pasta de saída>"""
import sys, csv, os
dump, codigo, saida = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, codigo)
import analise_dumps as A, validar_dados_reais as V, receita_sql

FASES = ["P20", "P30", "P50", "P60", "P70", "P80", "P90"]
cab = ["recipe", "cycle_index", "circuit", "revision_index", "label", "operator_stop", "cross_label", "invalid_data",
       "leveling_stop", "test_time_s"]
for f in FASES:
    cab += [f"{f}_enabled", f"{f}_value", f"{f}_min", f"{f}_max", f"{f}_target", f"{f}_time_s"]
os.makedirs(saida, exist_ok=True)
resumo = []
for rec, nome in (("13", "A"), ("39", "B")):
    D = A.carregar(dump, rec); cs, _ = A.avaliar_tudo(D)
    cs = sorted(cs, key=lambda c: (c["dt"], c["id"]))
    procs = sorted({c["proc"] for c in cs}); circ = {}
    for c in cs:
        circ.setdefault(c["proc"], "front" if str(D["cod_niv"][c["proc"]]) == "30" else "rear")
    rev = {}
    linhas = []
    for i, c in enumerate(cs, 1):
        r = rev.setdefault(c["par"], len(rev) + 1)
        pv = V.parse_valores_pv(c["valores"]); par = c["par_d"]
        row = [nome, i, circ[c["proc"]], r, int(c["falha"]), int(c["stop"]), int(c["cross"]), int(c["invalido"]),
               int(str(c["idf"]) == str(D["cod_niv"][c["proc"]])), c["tt"]]
        for f in FASES:
            p = par.get(f, {}) if isinstance(par.get(f), dict) else {}
            row += [p.get("ativo", ""), pv.get(f, ""), p.get("min", ""), p.get("max", ""), p.get("target", ""), p.get("tempo", "")]
        linhas.append(row)
    arq = os.path.join(saida, f"cycles_recipe_{nome}.csv")
    with open(arq, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(cab); w.writerows(linhas)
    pos = sum(1 for c in cs if c["falha"] and not c["stop"] and not c["cross"])
    resumo.append(f"Recipe {nome}: {len(cs)} cycles, {len(rev)} revisions, circuits {sorted(set(circ.values()))}, label=1 and not stop/cross: {pos}, stops {sum(c['stop'] for c in cs)}, cross {sum(c['cross'] for c in cs)}, invalid {sum(c['invalido'] for c in cs)}")
open(os.path.join(saida, "RESUMO.txt"), "w", encoding="utf-8").write("\n".join(resumo) + "\n")
print("\n".join(resumo))
