"""Escolhe um ciclo da Receita A para o exemplo corrente (G1). Roda só no PC; imprime só valores e limites, sem ID nem data."""
import sys
dump, codigo = sys.argv[1], sys.argv[2]
sys.path.insert(0, codigo)
import analise_dumps as A, validar_dados_reais as V
D = A.carregar(dump, "13"); cs, _ = A.avaliar_tudo(D)
alvo = [c for c in cs if c["falha"] and c["flags"] == {"janela_P90"} and not c["cross"] and not c["stop"] and "janela_P70" not in c["res"]]
print("candidatos", len(alvo))
c = alvo[len(alvo)//2]
print("idf", c["idf"], "tt", c["tt"])
print("pv", V.parse_valores_pv(c["valores"]))
print("par", {k: v for k, v in c["par_d"].items() if isinstance(v, dict) and ("min" in v or "target" in v)})
print("res", c["res"])
