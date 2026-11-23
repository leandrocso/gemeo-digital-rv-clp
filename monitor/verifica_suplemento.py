# -*- coding: utf-8 -*-
"""
verifica_suplemento.py -- roda, em modo SINTETICO, a sequencia de comandos que reproduz os scripts do suplemento sem nenhum dado real.

1. gera o dump sintetico (gerar_dados_sinteticos.py);
2. roda o monitor sintetico (main.py, main_online.py, testa_naofinito.py) e as validacoes/analises sobre o dump sintetico;
3. roda a bateria de testes (pytest tests/ -q), se o pytest estiver instalado;
4. imprime um quadro PASSOU/FALHOU por comando e sai com codigo 1 se algum falhar.

NAO roda o ESBMC (a prova formal e executada por `bash c/rodar_verificacao.sh`, que precisa do ESBMC) nem a parte que depende da listagem do CLP.
Uso:  python verifica_suplemento.py [--saida-dump dump_sintetico.sql] [--rapido]    (--rapido: bootstrap menor, sem pytest)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida-dump", default="dump_sintetico.sql")
    ap.add_argument("--rapido", action="store_true")
    a = ap.parse_args()
    d = a.saida_dump
    boot = "300" if a.rapido else "2000"
    cmds = [
        ("gerar dados sinteticos", ["gerar_dados_sinteticos.py", "--saida", d]),
        ("main.py (simulador + monitor)", ["main.py"]),
        ("main_online.py (monitor online)", ["main_online.py"]),
        ("testa_naofinito.py", ["testa_naofinito.py"]),
        ("validar_dados_reais.py receita 13", ["validar_dados_reais.py", "--sql", d, "--id-receita", "13"]),
        ("validar_dados_reais.py receita 39", ["validar_dados_reais.py", "--sql", d, "--id-receita", "39"]),
        ("validar_modelo_clp.py", ["validar_modelo_clp.py", "--sql", d, "--id-receita", "13"]),
        ("baseline_limiares.py", ["baseline_limiares.py", "--sql", d, "--id-receita", "13"]),
        ("baseline_estat.py (SPC robusto, McNemar, bootstrap)", ["baseline_estat.py", "--sql", d, "--id-receita", "13", "--bootstrap", boot]),
        ("investiga_residuos_p50.py (sem listagem do CLP)", ["investiga_residuos_p50.py", "--sql", d, "--id-receita", "13"]),
        ("analise_por_receita.py", ["analise_por_receita.py", "--sql", d]),
        ("amostra_auditoria.py", ["amostra_auditoria.py", "--sql", d, "--id-receita", "13"]),
        ("concordancia_auditoria.py --autoteste", ["concordancia_auditoria.py", "--autoteste"]),
    ]
    if not a.rapido:
        cmds.append(("pytest tests/", ["-m", "pytest", "tests", "-q", "-x", "-p", "no:cacheprovider"]))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    quadro, ruim = [], 0
    for nome, args in cmds:
        t0 = time.time()
        r = subprocess.run([sys.executable] + args, cwd=AQUI, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = r.returncode == 0
        ruim += not ok
        quadro.append((nome, "PASSOU" if ok else "FALHOU", time.time() - t0))
        print(f"[{'ok' if ok else 'XX'}] {nome} ({time.time()-t0:.0f} s)", flush=True)
        if not ok:
            print((r.stdout + r.stderr)[-1500:])
    print("\n" + "=" * 70)
    for nome, st, dt in quadro:
        print(f"{st:7s} {dt:6.0f} s  {nome}")
    print(f"\n{len(quadro) - ruim} de {len(quadro)} comandos passaram.")
    sys.exit(1 if ruim else 0)


if __name__ == "__main__":
    main()
