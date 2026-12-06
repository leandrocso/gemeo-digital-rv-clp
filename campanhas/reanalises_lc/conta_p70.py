"""Conta ciclos/revisões da Receita A em que a janela de P70 é avaliada (pergunta P70, LC 06/12). Roda só no PC."""
import sys, collections
dump, codigo = sys.argv[1], sys.argv[2]
sys.path.insert(0, codigo)
import analise_dumps as A, receita_sql
for rec in ("13", "39"):
    D = A.carregar(dump, rec); cs, _ = A.avaliar_tudo(D)
    com = [c for c in cs if "janela_P70" in c["res"]]
    revs = collections.Counter(str(c["par"]) for c in com)
    lims = collections.Counter((c["circ"] if "circ" in c else "?", c["par_d"]["P70"]["min"], c["par_d"]["P70"]["max"]) for c in com if "P70" in c["par_d"])
    print(rec, "ciclos", len(cs), "com janela P70", len(com), "revisoes", len(revs), "limites", dict(lims))
    print(" revisoes totais", len({str(c["par"]) for c in cs}))
