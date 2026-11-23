# -*- coding: utf-8 -*-
"""
construir_nucleo_c.py -- compila c/monitor_core.c como biblioteca compartilhada (c/libmonitor_core.{dll,so,dylib}) para nucleo_c.py.

Tenta, nesta ordem: variavel CC; gcc; clang; cc; `python -m ziglang cc` (pacote `ziglang`); cl (MSVC, precisa do ambiente do Visual Studio carregado).
Sem nenhum, termina com mensagem clara e NAO produz nada. O nucleo nao usa a biblioteca padrao (so int e double), entao nenhum cabecalho de sistema e necessario.

Uso: python construir_nucleo_c.py
Depois: python validar_dados_reais.py --sql DUMP --nucleo c   (e --nucleo py; as matrizes TP/FN/FP/TN tem de ser iguais)
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(AQUI, "c")
FUNCOES_EXPORTADAS = ("nao_finito", "check_janela_na_fase", "check_perda_maxima", "check_falha_nao_reportada",
                      "check_phi4_duracao_fases", "check_transicoes_validas", "check_phi5_duracao_ciclo", "check_phi6_sequencia_ativa")


def main():
    ext = {"Windows": ".dll", "Darwin": ".dylib"}.get(platform.system(), ".so")
    saida = os.path.join(C, "libmonitor_core" + ext)
    fonte = os.path.join(C, "monitor_core.c")
    candidatos = []
    if os.environ.get("CC"):
        candidatos.append(os.environ["CC"].split())
    for nome in ("gcc", "clang", "cc"):
        if shutil.which(nome):
            candidatos.append([nome])
    try:
        import ziglang  # noqa: F401
        candidatos.append([sys.executable, "-m", "ziglang", "cc"])
    except ImportError:
        pass
    for cc in candidatos:
        cmd = cc + ["-O2", "-shared", "-o", saida, fonte, "-I", C] + ([] if platform.system() == "Windows" else ["-fPIC"])
        # clang no modo MSVC nao exporta nada por padrao; exporta-se no link, sem alterar o monitor_core.c verificado.
        if platform.system() == "Windows" and os.path.basename(cc[0]).lower().startswith("clang"):
            cmd += ["-Wl,/EXPORT:" + f for f in FUNCOES_EXPORTADAS]
        print("tentando:", " ".join(cmd))
        if subprocess.run(cmd).returncode == 0 and os.path.isfile(saida):
            print("ok ->", saida)
            return 0
    if shutil.which("cl"):
        cmd = ["cl", "/nologo", "/LD", "/O2", fonte, f"/Fe:{saida}", f"/I{C}"]
        print("tentando:", " ".join(cmd))
        if subprocess.run(cmd, cwd=C).returncode == 0 and os.path.isfile(saida):
            print("ok ->", saida)
            return 0
    print("ERRO: nenhum compilador C utilizavel (gcc, clang, cc, zig cc, cl). Instale um (por exemplo `pip install ziglang`, ou MinGW/LLVM/Visual Studio Build Tools) e rode de novo.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
