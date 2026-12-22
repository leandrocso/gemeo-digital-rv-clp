"""Running example of the article (Recipe A, rear circuit, revision 45): the recorded values with SYNTHETIC step instants, through the online monitor.
Every step lasts its expected time; the values are those of the anonymized cycle 3993. Second run: P50 held 30 s beyond its deadline. Third: P60 entered straight from P42.
Usage (from monitor/): python exemplo_ciclo_online.py"""
import csv, os
import plc_model as plc
from online_monitor import MonitorOnline, Evento
AQUI = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(AQUI, "..", "dados", "ciclos_anonimizados", "cycles_recipe_A.csv"), encoding="utf-8") as f:
    c = next(r for r in csv.DictReader(f) if r["cycle_index"] == "3993")
assert c["revision_index"] == "45" and c["circuit"] == "rear"
par = {}
for p in (20, 30, 50, 60, 70, 80, 90):
    d = dict(ativo=int(c[f"P{p}_enabled"]), tempo=float(c[f"P{p}_time_s"]))
    if p in (30, 60): d["target"] = float(c[f"P{p}_target"])
    else: d["min"], d["max"] = float(c[f"P{p}_min"]), float(c[f"P{p}_max"])
    par[f"P{p}"] = d
par["P100"] = dict(ativo=1)   # leveling is active in Recipe A; its time is not in the anonymized data, so it has no deadline here
ROTA = [10, 15, 20, 30, 40, 42, 50, 60, 80, 90, 100, 110, 120, 130, 135, 10]

def roda(nome, rota, extra=None):
    m = MonitorOnline("traseira", par); t = 0.0
    for p in rota:
        m.evento(Evento(t, "passo", p))
        if f"P{p}_value" in c and c[f"P{p}_value"]: m.evento(Evento(t + .01, "resultado", float(c[f"P{p}_value"]), p))
        if p == 90: m.evento(Evento(t + .02, "falha", 90))
        dur = plc.tempo_esperado_s(p, par) or 2.0
        fim = t + dur + (extra or {}).get(p, 0.0)
        while t + .5 < fim: t += .5; m.tick(t)
        t = fim
    r = m.ciclos[0]
    print(nome, "| steps", len(r.passos), "|", r.classe, "|", [(v.prop, v.passo, v.detalhe) for v in r.violacoes])
    return m

m = roda("nominal instants", ROTA)
print("edges", len(m.edge_from), "deadlines", {p: round(m.t_max[plc.IDX[p]], 1) for p in ROTA[2:-1]})
lim = m.t_max[plc.IDX[50]]; roda("P50 overrun", ROTA, {50: lim - plc.tempo_esperado_s(50, par) + 30})
roda("P42 -> P60", [p for p in ROTA if p != 50])
