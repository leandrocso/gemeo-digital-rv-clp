# -*- coding: utf-8 -*-
"""E2 (reforço b, 20/12/2026): permanência MÍNIMA em φ8 (φ8min) na injeção de faltas, OFFLINE (logs já gravados; sem Docker).
Regra fixada antes de rodar = R3 da linha de base estilo Alla (J5), sem parâmetro novo:
  alarme φ8min em de -> para se: de sai pelo fim do temporizador (TIMER_FIXO_S, P72, P20, P30, P60), está ativo na receita,
  a saída é pela aresta nominal sem código de falha (f == 0), não é o aborto em P40, e dur < tempo esperado / 1,2 − Δ (Δ = 1 s).
Base = variante do artigo (p40 condicional + inativos < 1 s fora do traço). Reaproveita analisa_injecao_v25.py SEM alterá-lo;
saída em ./resultados/<variante> (nada é gravado em V32).
Uso (desta pasta): python3 -I analisa_e2_phi8min.py <pasta V32/04_Resultados/injecao_falhas_v25> --variante NOME [--com-phi8min] [opções do v25]"""
import importlib.util, os, sys
sys.dont_write_bytecode = True
R25 = sys.argv.pop(1)
COM = "--com-phi8min" in sys.argv
if COM: sys.argv.remove("--com-phi8min")
spec = importlib.util.spec_from_file_location("v25", os.path.join(R25, "ferramentas", "analisa_injecao_v25.py"))
v25 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v25)
v25.R25 = os.path.dirname(os.path.abspath(__file__))          # saída aqui
plc = v25.plc
v25.NOME["phi8min"] = "φ8min"
SAI_POR_TIMER = set(plc.TIMER_FIXO_S) | {72, 20, 30, 60}
_orig = v25.monitora_v25

def phi8min(tr2, par):
    out = []
    for j in range(1, len(tr2)):
        t, de, para, f = tr2[j]
        t_ent, f_ent = tr2[j - 1][0], tr2[j - 1][3]
        dur = t - t_ent
        ativo = de not in plc.PASSOS_DE_RECEITA or par.get(f"P{de}", {}).get("ativo", 1) == 1
        te = plc.tempo_esperado_s(de, par)
        if te is None or not ativo or (de == 40 and f_ent != 0):
            continue
        if de in SAI_POR_TIMER and plc.eh_nominal(de, para) and f == 0 and dur < te / plc.MARGEM_PHI4 - plc.ATRASO_PUBLICACAO_S:
            out.append(("phi8min", de, t, f"dur {dur:.2f} s < {te / plc.MARGEM_PHI4 - plc.ATRASO_PUBLICACAO_S:.2f} s"))
    return out

def monitora_e2(tr, fl, tfim, par, publicada=False):
    ciclos = _orig(tr, fl, tfim, par, publicada)
    if not COM or (v25.CFG["props"] is not None and "phi8min" not in v25.CFG["props"]):
        return ciclos
    extra = phi8min(v25.filtra_inativos(tr, par, v25.CFG["min_vis"]), par)
    out = []
    for ti, tf, vs in ciclos:
        nv = list(vs) + [a for a in extra if ti <= a[2] <= tf]
        nv.sort(key=lambda x: x[2])
        out.append((ti, tf, nv))
    return out

v25.monitora_v25 = monitora_e2
v25.main()
