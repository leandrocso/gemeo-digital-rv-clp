# -*- coding: utf-8 -*-
"""gera_resumo.py -- monta resumo.md da injecao de falhas a partir de resultado_por_mutante.csv, falsos_alarmes_original.csv,
_resumo_orig.json e logs/_tempos.csv (rodar depois de analisa_injecao.py)."""
import csv
import json
import os
import re
from collections import Counter

AQUI = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(AQUI)
res = list(csv.DictReader(open(os.path.join(R, "resultado_por_mutante.csv"), encoding="utf-8"), delimiter=";"))
fa = list(csv.DictReader(open(os.path.join(R, "falsos_alarmes_original.csv"), encoding="utf-8"), delimiter=";"))
orig = json.load(open(os.path.join(R, "_resumo_orig.json"), encoding="utf-8"))
tempos = [l.strip().split(";") for l in open(os.path.join(R, "logs", "_tempos.csv"), encoding="utf-8") if l.startswith(("A", "B", "C", "D", "E", "O"))]
seg = [int(re.sub(r"\D", "", t[2])) for t in tempos if len(t) > 2]
extra = json.load(open(os.path.join(R, "_execucao.json"), encoding="utf-8")) if os.path.isfile(os.path.join(R, "_execucao.json")) else {}


RAZAO = {  # leitura do codigo mutado + arestas novas observadas (resultado_por_mutante.csv)
    "A03": "faixa de P80 invertida: P80 passa a sair por faixa alta (falha 81) para P100; 80→100 é aresta de desvio legal e P100 não estoura o prazo",
    "A07": "na emergência com o passo = 15 o programa deixa de ir a P0; muda só o tempo de permanência em passos sem prazo (P15/P10), nenhuma aresta nova",
    "B04": "P30 fica mais curto (×0,5); φ8 só limita a duração por cima, e não há aresta nova",
    "B11": "timeout de P80 pela metade: falha 83 mais cedo, 80→100 é aresta de desvio legal e a duração fica abaixo do prazo",
    "C05": "85→100 é aresta legal do grafo (desvio de falha de P85); sem estouro de prazo. O ciclo fica com desvio sem código de falha, o que o monitor só classifica (“inconsistente”) e não conta como violação",
    "D02": "sem o código 30, P40 segue o ramo nominal (40→42→50) em vez do aborto; a sequência resultante é nominal e legal",
    "E02": "P30 sai sem esperar o timer (mais curto); φ8 só limita por cima",
    "E07": "P72 avança sem os 10 s (mais curto); φ8 só limita por cima",
    "E09": "P80 deixa de sair por vazão parada e só sai por timeout (falha 83) para P100: aresta de desvio legal, dentro do prazo T×1,2+1 s",
}


def razao(r):
    if r["id"] in RAZAO and r["det_rodada"] != "1":
        return RAZAO[r["id"]]
    if r["equivalente"] == "1":
        return ""
    if r["difere_so_no_codigo_de_falha"] == "1":
        return "sequência de passos idêntica; só muda o código de falha (φ8/φ10 não olham o código)"
    if r["det_rodada"] == "1":
        return ""
    if r["arestas_fora_do_grafo"]:
        return f"tem arestas fora do grafo ({r['arestas_fora_do_grafo']}), mas não acusadas no ciclo correspondente — ver CSV"
    return ("todas as trocas do mutante são arestas do grafo do CLP e as permanências ficaram dentro de T_max: o desvio imita um caminho "
            "legítimo (falha/aborto, passo sem prazo ou salto)")


n = len(res)
eq = [r for r in res if r["equivalente"] == "1"]
neq = [r for r in res if r["equivalente"] != "1"]
det = {m: [r for r in neq if r[f"det_{m}"] == "1"] for m in ("rodada", "publicada", "recipe_a")}
nd = [r for r in neq if r["det_rodada"] != "1"]
esp = [r for r in det["rodada"] if r["especifica"] == "1"]
cond = Counter(r["cond"] for r in det["rodada"])
cond_esp = Counter(r["cond"] for r in esp)
fa_cfg = Counter(x["config"] for x in fa)
fa_tipo = {m: Counter(f"{x['prop']} em P{x['passo']}" if x["passo"] else x["prop"] for x in fa if x["config"] == m) for m in ("rodada", "publicada", "recipe_a")}
op = Counter(r["operador"][0] for r in res)
op_eq = Counter(r["operador"][0] for r in eq)
op_det = Counter(r["operador"][0] for r in det["rodada"])
op_esp = Counter(r["operador"][0] for r in esp)
atrasos = [float(r["atraso_s"]) for r in det["rodada"] if r["atraso_s"]]

L = ["# Injeção de falhas na tradução do programa do CLP — v23\n",
     "Resposta ao item C1 do parecer. Pergunta: o monitor online detecta falhas injetadas na lógica do CLP **sem usar o rótulo do controlador** (o código de falha "
     "que o próprio CLP publica) e **sem o oráculo do modelo** (`analisa_conformidade.py` não é usado)? Tudo rodou neste computador, em contêineres sem rede; "
     "a tradução do fabricante e os dados não saíram da máquina.\n",
     "## Totais\n",
     f"- Mutantes: **{n}** (A relacional/faixa {op['A']}, B preset de temporizador {op['B']}, C destino trocado {op['C']}, D supressão de falha {op['D']}, E condição removida {op['E']}).",
     f"- Equivalentes (sequência de trocas de passo `(t, de, para)` idêntica à do original nos 6 scripts): **{len(eq)}** ({', '.join(r['id'] for r in eq) or '—'}).",
     f"- Não equivalentes: **{len(neq)}**.",
     f"- Detectados pelo monitor (configuração principal, observação perfeita, receita da rodada): **{len(det['rodada'])} de {len(neq)}** não equivalentes "
     f"({100 * len(det['rodada']) / max(1, len(neq)):.0f} %). Por condição que acusou primeiro: " + ", ".join(f"{k} {v}" for k, v in sorted(cond.items())) + ".",
     f"  - **Específicos** (o par condição/passo da detecção nunca aparece como alarme no original): **{len(esp)}** — " + ", ".join(f"{k} {v}" for k, v in sorted(cond_esp.items())) + "; "
     f"os outros {len(det['rodada']) - len(esp)} foram acusados por um padrão que o original também produz como falso alarme (em outro ciclo), ver abaixo.",
     f"  - Atraso até a detecção (da primeira troca de passo divergente ao ⊥): mediana {sorted(atrasos)[len(atrasos) // 2]:.1f} s, mín. {min(atrasos):.1f} s, máx. {max(atrasos):.1f} s." if atrasos else "",
     f"- Sensibilidade: vendo só os passos publicados ao PC (≥ 1 s): **{len(det['publicada'])}** detectados; com a receita 13 (Recipe A) pura: **{len(det['recipe_a'])}**.",
     f"- Não detectados e não equivalentes: **{len(nd)}** ({', '.join(r['id'] for r in nd) or '—'}); razões na tabela.",
     f"- Falsos alarmes no ORIGINAL (6 scripts, {orig['trocas_orig']} trocas de passo, {orig['ciclos_orig']['rodada']} ciclos): **{fa_cfg['rodada']}** alarmes em "
     f"{orig['ciclos_orig_alarme']['rodada']} ciclos na configuração principal — " + "; ".join(f"{k}: {v}" for k, v in fa_tipo["rodada"].most_common()) + ". "
     f"Publicada: {fa_cfg['publicada']} ({'; '.join(f'{k}: {v}' for k, v in fa_tipo['publicada'].most_common())}). "
     f"Recipe A pura: {fa_cfg['recipe_a']} ({'; '.join(f'{k}: {v}' for k, v in fa_tipo['recipe_a'].most_common())}).",
     "- Linha de base de limiares fixos (só faixa de valor e perda, sem tempo nem sequência): **não teria como detectar nenhum mutante com os dados que a execução "
     "produz**. As linhas CF não trazem nenhum valor medido; só trazem passo, código de falha, MAQUINA_OK e o rótulo do estímulo `SENS passo:0|1|2` "
     "(valor dentro, abaixo ou acima da faixa), que é entrada escolhida pelo driver, não saída do programa. Mesmo com os valores, um limiar fixo sobre o valor "
     "acusaria igualmente o original e o mutante, porque o estímulo é o mesmo; o que o mutante muda é a decisão do programa (passo seguinte, tempo), e isso só é "
     "visível com tempo e sequência.",
     "",
     "### Por operador\n", "| Operador | Mutantes | Equivalentes | Detectados | Específicos |", "|---|---:|---:|---:|---:|"]
for k, nome in (("A", "A relacional / faixa"), ("B", "B preset de temporizador"), ("C", "C destino trocado"), ("D", "D supressão de falha"), ("E", "E condição removida")):
    L.append(f"| {nome} | {op[k]} | {op_eq[k]} | {op_det[k]} | {op_esp[k]} |")
L += ["", "## Por mutante\n",
      "| Id | Operador | Rede | Descrição | Equiv. | Detectado | Condição (passo) | Atraso s | Específico | Publicada | Recipe A | Razão (não detectado) | Linha de base |",
      "|---|---|---|---|---|---|---|---:|---|---|---|---|---|"]
for r in res:
    L.append(f"| {r['id']} | {r['operador'][0]} | {r['rede']} | {r['descricao']} | {'sim' if r['equivalente'] == '1' else 'não'} | "
             f"{'—' if r['equivalente'] == '1' else ('sim' if r['det_rodada'] == '1' else 'não')} | {r['cond']}{' (P' + r['passo_det'] + ')' if r['passo_det'] else ''} | "
             f"{r['atraso_s']} | {'sim' if r['especifica'] == '1' else ('não' if r['det_rodada'] == '1' else '')} | {r['cond_publicada'] or ('—' if r['equivalente'] == '1' else 'não')} | "
             f"{r['cond_recipe_a'] or ('—' if r['equivalente'] == '1' else 'não')} | {razao(r)} | não (CF sem valores) |")
L += ["", "## Falsos alarmes no original (configuração principal)\n", "| Script | Ciclo | Condição | Passo | t (s) | Detalhe |", "|---|---:|---|---|---:|---|"]
for x in fa:
    if x["config"] == "rodada":
        L.append(f"| {x['script']} | {x['ciclo']} | {x['prop']} | {x['passo']} | {x['t_det']} | {x['detalhe']} |")
L += ["", "Leitura: φ8 em P40 = aborto (falha ≠ 0) esperando a pressão cair abaixo de 0,2 bar; o prazo do monitor é o do timer fixo (5 s × 1,2 + 1 s = 7 s), "
      "mas o programa só sai quando a pressão cai, e o driver mantém o sensor no meio da faixa de P40 (0,25). φ10 com um passo desabilitado = o programa passa "
      "1 ciclo de scan (10 ms) pelo passo desabilitado; na observação publicada (≥ 1 s) isso some. φ9 = trecho P20→P110 no limite analítico.\n",
      "## Método\n",
      "- **Mutantes**: `ferramentas/gera_mutantes.py` sobre uma cópia de `blocks.c` (o original não foi alterado; SHA-256 no manifesto). Restritos às redes "
      "`PASSO nnn` de `FC_CABECOTE_SEQUENCIA_A0` (cabeçote dianteiro) e ao `FB_FUNC_IN_RANGE` (comparador de faixa chamado por essas redes; A09, A10). "
      "Manifesto com diff: `mutantes/manifesto.md` e `mutantes/manifesto.csv`; cada mutante em `mutantes/<id>/blocks.c` e `mutante.diff`.",
      "- **Execução**: o mesmo driver do teste de conformidade, sem alteração (`03_Codigo/rv_monitor/conformidade`: `main_conf.c`, `rand_driver.inc`, "
      "`rodar_conformidade.sh`, mesmas flags de gcc), um contêiner `esbmc-gcc:24.04` (= `08_Ambiente/run/Dockerfile.gcc`) por variante, `--network none`, 8 variantes em paralelo, "
      "`W=1 K=0 PAT='*'`.",
      "- **Sementes/scripts (iguais para todos)**: `cob_001`, `cob_002`, `cob_003` (perfil cobertura, sementes 1–3, 900 s simulados cada) e `conf_001`, `conf_002`, "
      "`conf_003` (perfil caos, sementes 1–3, 600 s simulados cada) — 4.500 s simulados por variante. O plano era 10 scripts (…_005); com 8 contêineres em paralelo "
      "cada simulação ficou ≈2,5× mais lenta e o total passaria de 7 h, então o conjunto foi reduzido a 6 **antes** de qualquer mutante completar (os 4 scripts tirados "
      "estão em `_trabalho/scripts_fora_do_conjunto/`).",
      "- **Reprodutibilidade do original**: os 6 logs do original são **idênticos byte a byte** aos logs do teste de conformidade v20 "
      "(`03_Codigo/programa_clp_em_C_fabricante/validacao_v20/conformidade_logs`). Nenhum número antigo mudou.",
      "- **Monitor**: `ferramentas/analisa_injecao.py` importa `online_monitor.MonitorOnline` do projeto sem alteração (o código congelado não foi tocado; nem `__pycache__` "
      "foi gravado). As condições são as funções verificadas do núcleo: φ8 = `guarda.check_phi8_guardado` → `monitor_core.check_phi4_duracao_fases`; φ10 = "
      "`monitor_core.check_transicoes_validas`; φ9 = `guarda.check_phi9_guardado`. Eventos: passo inicial e uma mudança de passo por linha `CF,TR` (mais `CF,FL`); tick de 0,5 s até o fim da rodada.",
      "- **Parâmetros**: estrutura da receita Recipe A (`config_receita13.json`, frontal), com ATIVO e TEMPO de cada passo tirados da receita efetiva da rodada "
      "(linhas `CF,REC` do original, iguais para todos os mutantes), como no teste de conformidade; P20 = 10 s (TON fixo do programa). Margem φ8 = 1,2 × tempo + 1 s; "
      "φ9 = limite analítico `plc_model.t_ciclo_max_analitico`. Sensibilidade: `publicada` (só passos ≥ 1 s, o que o PC veria) e `recipe_a` (receita 13 sem ajuste).",
      "- **Equivalente**: sequência `(t, de, para)` das linhas `CF,TR` idêntica à do original nos 6 scripts.",
      "- **Detectado**: em algum ciclo k o mutante tem uma violação (condição, passo) que o ciclo k do original, com o mesmo script, não tem. **Atraso**: do instante "
      "em que a primeira troca de passo diverge (a primeira das duas trocas que deixam de coincidir) até o ⊥. **Específico**: o par (condição, passo) nunca "
      "aparece como alarme no original.",
      f"- **Tempo total**: {extra.get('parede', '—')} de parede para o original (1.899 s, rodado sozinho com 10 scripts, dos quais valem os 6 do conjunto) e os {len(seg)} mutantes; por mutante {min(seg) / 60:.0f}–{max(seg) / 60:.0f} min "
      f"(soma {sum(seg) / 3600:.1f} h de contêiner)." if seg else "",
      "",
      "- **Interrupção e reaproveitamento**: o computador foi suspenso em 21/11 às ≈18:56 UTC; os 25 mutantes completos antes disso (A01–B14) e o original foram "
      "reaproveitados; os 11 que estavam em execução ou foram lançados ao acordar (C01–C09, D01, D02) foram descartados (`logs/_invalidos_queda_20261121/`) e, com os demais "
      "pendentes, refeitos do zero em 22/11. Ver `ESTADO_RETOMADA.md`. A simulação é determinística (tempo simulado), então o resultado não depende de quando rodou.",
      "",
      "## Comandos exatos\n", "```bash",
      "# a partir de Seminario/Entrega_v20/04_Resultados/injecao_falhas_v23 (Git Bash, Docker Desktop)",
      "python -I ferramentas/gera_mutantes.py ../../03_Codigo/programa_clp_em_C_fabricante/plc_pc25a01_sim/sim/blocks.c mutantes",
      "# _trabalho/pkg/<id>/sim = copia de plc_pc25a01_sim/sim com mutantes/<id>/blocks.c; _trabalho/conf = main_conf.c, rand_driver.inc, rodar_conformidade.sh + scripts/ (6)",
      "bash ferramentas/rodar_mutantes.sh 8 ORIG A01 ... E11     # cada variante:",
      "#   docker run --rm --network none --memory 1g -e W=1 -e K=0 -e PAT='*' -v <pkg/id>:/pkg:ro -v <conf>:/conf:ro -v <logs/id>:/out esbmc-gcc:24.04 bash /conf/rodar_conformidade.sh",
      "python -I -X utf8 ferramentas/analisa_injecao.py",
      "python -I -X utf8 ferramentas/gera_resumo.py", "```",
      "",
      "## Arquivos\n",
      "- `resultado_por_mutante.csv` (uma linha por mutante), `csv/<id>.csv` (por mutante × script × configuração), `falsos_alarmes_original.csv`, "
      "`logs/<id>/*.csv` (linhas CF), `logs/_tempos.csv`, `mutantes/manifesto.*`, `ferramentas/`."]
with open(os.path.join(R, "resumo.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(x for x in L if x is not None) + "\n")
print(f"mutantes {n}; equivalentes {len(eq)}; detectados {len(det['rodada'])} (especificos {len(esp)}) {dict(cond)}; nao detectados nao equiv {len(nd)}; "
      f"falsos alarmes orig {fa_cfg['rodada']}; publicada {len(det['publicada'])}; recipe_a {len(det['recipe_a'])}")
