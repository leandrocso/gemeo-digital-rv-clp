# -*- coding: utf-8 -*-
"""
consolida_mutacao.py -- item 2 (v19): junta as campanhas de mutacao (principal com os harnesses novos, reexecucao dos "sem veredito" com tempo maior e a de phi8)
num relatorio unico: taxa de mortes por funcao e sobreviventes classificados.

Regra de consolidacao: o veredito final de um mutante e o da campanha mais LONGA em que houve veredito (a reexecucao so substitui um SEM_VEREDITO da principal).
Classes dos sobreviventes (julgamento manual, nao da ferramenta): equivalente | informativo | fora_do_escopo | lacuna_da_prova | A_CLASSIFICAR.
A tabela CLASSE_MANUAL abaixo guarda o julgamento ja feito (campanha de 04/11/2026); um sobrevivente que nao esteja nela aparece como A_CLASSIFICAR e exige leitura do codigo.

Uso:  python consolida_mutacao.py [--principal resultados/mutacao/mutacao_v19.csv] [--reexec resultados/mutacao/mutacao_v19_semveredito.csv]
                                  [--phi8 resultados/mutacao/mutacao_v19_phi8.csv] [--saida resultados/mutacao]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os

CLASSE_MANUAL = {
    # ID: (classe, justificativa curta)   -- ver resultados/mutacao/analise_sobreviventes.md
    "G014": ("fora_do_escopo", "limite NaN isolado; os harnesses supoem limites finitos"),
    "G018": ("equivalente", "so muda o campo `limite` quando v == 0,0 no ramo de nao finitos"),
    "G090": ("equivalente", "`achou` so e comparado com 0"),
    "G153": ("equivalente", "com n == num_active os dois ramos valem o mesmo"),
    "G142": ("informativo", "so muda `valor_observado` no ramo 'fim do ciclo nao ocorreu'"),
    "G143": ("informativo", "idem G142"),
    "G147": ("informativo", "so muda `indice_fase` no ramo de t_out nao finito"),
    "G148": ("informativo", "idem G147"),
    "G023": ("lacuna_da_prova", "violado = 2 (janela)"),
    "G029": ("lacuna_da_prova", "violado = 2 (janela)"),
    "G049": ("lacuna_da_prova", "violado = 2 (perda)"),
    "G137": ("lacuna_da_prova", "violado = 2 (phi9)"),
}


def le(caminho):
    if not caminho or not os.path.isfile(caminho):
        return {}
    with open(caminho, encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f, delimiter=";")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--principal", default=os.path.join("resultados", "mutacao", "mutacao_v19.csv"))
    ap.add_argument("--reexec", default=os.path.join("resultados", "mutacao", "mutacao_v19_semveredito.csv"))
    ap.add_argument("--phi8", default=os.path.join("resultados", "mutacao", "mutacao_v19_phi8.csv"))
    ap.add_argument("--classes-extra", default=os.path.join("resultados", "mutacao", "classes_extra.json"),
                    help="JSON {id: [classe, justificativa]} com o julgamento manual dos sobreviventes NOVOS (ex.: de phi8)")
    ap.add_argument("--saida", default=os.path.join("resultados", "mutacao"))
    a = ap.parse_args()
    classes = dict(CLASSE_MANUAL)
    if os.path.isfile(a.classes_extra):
        with open(a.classes_extra, encoding="utf-8") as f:
            classes.update({k: tuple(v) for k, v in json.load(f).items()})
    base = le(a.principal)
    re_ = le(a.reexec)
    p8 = le(a.phi8)
    final = {}
    for i, r in {**base, **p8}.items():
        v, t, h = r["veredito"], r["tempo_s"], r["harness"]
        origem = "principal" if i in base else "phi8"
        if v == "SEM_VEREDITO" and i in re_ and re_[i]["veredito"] != "SEM_VEREDITO":
            v, t, h, origem = re_[i]["veredito"], re_[i]["tempo_s"], re_[i]["harness"], "reexecucao"
        elif v == "SEM_VEREDITO" and i in re_:
            origem = "reexecucao (continua sem veredito)"
        final[i] = dict(id=i, funcao=r["funcao"], operador=r["operador"], veredito=v, tempo_s=t, harness=h, origem=origem, descricao=r["descricao"])
    por = collections.defaultdict(list)
    for r in final.values():
        por[r["funcao"]].append(r)
    L = ["# Mutação de `c/monitor_core.c` — consolidação da v19", "",
         f"Fontes: principal = `{os.path.basename(a.principal)}` ({len(base)} mutantes, harnesses com a asserção `violado ∈ {{0,1}}`); "
         f"reexecução dos sem veredito = `{os.path.basename(a.reexec)}` ({len(re_)}); φ8 = `{os.path.basename(a.phi8)}` ({len(p8)}). Total consolidado: **{len(final)}** mutantes.", "",
         "| função | mutantes | mortos | sobreviventes | sem conclusão | inválidos | taxa de mortes |", "|---|---|---|---|---|---|---|"]
    T = collections.Counter()
    for fun, lst in sorted(por.items()):
        c = collections.Counter(r["veredito"] for r in lst)
        T.update(c)
        taxa = f"{100*c['MORTO']/(c['MORTO']+c['SOBREVIVENTE']):.1f}%" if c["MORTO"] + c["SOBREVIVENTE"] else "—"
        L.append(f"| `{fun}` | {len(lst)} | {c['MORTO']} | {c['SOBREVIVENTE']} | {c['SEM_VEREDITO']} | {c['INVALIDO']} | {taxa} |")
    taxa = f"{100*T['MORTO']/(T['MORTO']+T['SOBREVIVENTE']):.1f}%" if T["MORTO"] + T["SOBREVIVENTE"] else "—"
    L.append(f"| **total** | {len(final)} | {T['MORTO']} | {T['SOBREVIVENTE']} | {T['SEM_VEREDITO']} | {T['INVALIDO']} | **{taxa}** |")
    sem8 = [r for r in final.values() if r["funcao"] != "check_phi4_duracao_fases"]
    c8 = collections.Counter(r["veredito"] for r in sem8)
    L += ["", f"Sem φ8: {len(sem8)} mutantes, {c8['MORTO']} mortos, {c8['SOBREVIVENTE']} sobreviventes, {c8['SEM_VEREDITO']} sem conclusão → taxa "
          f"{100*c8['MORTO']/max(1, c8['MORTO']+c8['SOBREVIVENTE']):.1f}%. (v18, harnesses antigos: 153 / 12 / 15 → 92,7%.)", "",
          "## Sobreviventes classificados", "", "| ID | função | classe | justificativa | mutação |", "|---|---|---|---|---|"]
    cont = collections.Counter()
    for i in sorted(final):
        r = final[i]
        if r["veredito"] == "SOBREVIVENTE":
            cl, why = classes.get(i, ("A_CLASSIFICAR", "ler o código do mutante e dizer se o veredito 0/1 muda"))
            cont[cl] += 1
            L.append(f"| {i} | `{r['funcao']}` | **{cl}** | {why} | {r['descricao'][:110].replace('|', '/')} |")
    L += ["", "Contagem por classe: " + (", ".join(f"{k} = {v}" for k, v in sorted(cont.items())) or "nenhum sobrevivente"), "",
          "## Sem conclusão (depois da reexecução com tempo maior)", ""]
    for i in sorted(final):
        r = final[i]
        if r["veredito"] in ("SEM_VEREDITO", "INVALIDO"):
            L.append(f"- `{i}` {r['veredito']} ({r['funcao']}; {r['origem']}; harness: {r['harness']}) {r['descricao'][:120]}")
    L += ["", "## Mutantes mortos pela asserção nova (lacuna `violado == 2` da v18)", ""]
    for i in ("G023", "G029", "G049", "G137"):
        if i in final:
            L.append(f"- `{i}`: {final[i]['veredito']} ({final[i]['harness']})")
    with open(os.path.join(a.saida, "mutacao_consolidada_v19.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(a.saida, "mutacao_consolidada_v19.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["id", "funcao", "operador", "veredito", "classe", "origem", "tempo_s", "harness", "descricao"])
        for i in sorted(final):
            r = final[i]
            cl = classes.get(i, ("A_CLASSIFICAR",))[0] if r["veredito"] == "SOBREVIVENTE" else ""
            wr.writerow([i, r["funcao"], r["operador"], r["veredito"], cl, r["origem"], r["tempo_s"], r["harness"], r["descricao"]])
    print("\n".join(L[:20]))


if __name__ == "__main__":
    main()
