# -*- coding: utf-8 -*-
"""gera_buchi_spot.py -- GERA com o Spot o automato de Buchi de !phi_L e as 4 tabelas do monitor (item ii do retorno do professor).

Substitui o automato feito a mao e a busca por forca bruta de liveness_clp.py (ate a v31). Roda SO onde o Spot esta instalado
(conteiner condaforge/miniforge3 + `conda install -c conda-forge spot`; ver rodar_spot.sh). Grava, nesta pasta:

    buchi_spot.json      automato (HOA do Spot), sucessores por letra, as 4 tabelas, as provas e as versoes  <- lido por liveness_clp.py
    negphi_spot.hoa      saida bruta de `ltl2tgba -B -H -f '!G(ini -> F(fim | alm))'`
    evidencias/log_<UTC>.txt   cada comando, sua saida e o hash dos arquivos (evidencia para o suplemento)

Passos (cada um PARA o script se falhar -- nada e gravado em buchi_spot.json sem todas as provas):
  1. ltl2tgba -B traduz a negacao SINTATICA de phi_L (!G(ini -> F(fim | alm))) em um automato de Buchi com aceitacao por estado.
  2. Provas de equivalencia de LINGUAGEM (decisao exata do Spot, nao amostragem):
       a. formula: F(ini & G(!fim & !alm)) == !G(ini -> F(fim | alm))            (a negacao usada no texto esta certa)
       b. automato do Spot == automato da formula !phi_L                         (spot.are_equivalent e autfilt --equivalent-to)
       c. automato do Spot == automato feito a mao (manual.hoa, v31)              (a troca nao muda o monitor)
       d. automato do Spot  x  automato de phi_L = vazio                          (nenhuma palavra satisfaz phi e !phi)
  3. Tabelas do monitor de 4 valores (macroestado S = subconjunto dos estados do Spot; bit q = estado q), calculadas pelo Spot:
       delta[S][l]     sucessor de S pela letra l
       stutter[S][l]   S . l^omega e aceita?               (produto com o automato de l^omega nao vazio)
       vazio[S]        L(A a partir de S) vazia?            (is_empty)            -> phi satisfeita em definitivo (top)
       universal[S]    L(A a partir de S) = tudo?           (complemento vazio)   -> phi violada em definitivo (bottom)
     A universalidade agora e EXATA (complemento); ate a v31 era busca de lacos com |u|,|v| <= 2.
Letra l = ini | fim<<1 | alm<<2 (a mesma de liveness_clp.py); as proposicoes sao casadas PELO NOME (o Spot as ordena ini, alm, fim).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys

import buddy
import spot

AQUI = os.path.dirname(os.path.abspath(__file__))
PHI = "G(ini -> F(fim | alm))"
NEG_SINTATICA = f"!{PHI}"
NEG_TEXTO = "F(ini & G(!fim & !alm))"           # como aparece no artigo e em buchi_tabelas.h
APS = ("ini", "fim", "alm")                     # bit 0, 1, 2 da letra
NUM_LETRAS = 8
CMD_TRADUZ = ["ltl2tgba", "-B", "-H", "-f", NEG_SINTATICA]

LOG: list[str] = []


def log(msg: str = "") -> None:
    print(msg)
    LOG.append(msg)


def sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def roda(cmd: list[str]) -> str:
    log("$ " + " ".join(repr(c) if " " in c else c for c in cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    log(r.stdout.rstrip())
    if r.stderr.strip():
        log("[stderr] " + r.stderr.rstrip())
    if r.returncode != 0:
        falha(f"comando saiu com {r.returncode}")
    return r.stdout


def falha(msg: str) -> None:
    log("FALHOU: " + msg)
    _grava_log("FALHOU")
    sys.exit(1)


def prova(nome: str, ok: bool) -> bool:
    log(f"  [{'OK ' if ok else 'NAO'}] {nome}")
    if not ok:
        falha(nome)
    return True


def _grava_log(status: str) -> str:
    os.makedirs(os.path.join(AQUI, "evidencias"), exist_ok=True)
    nome = os.path.join(AQUI, "evidencias", f"log_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}_{status}.txt")
    with open(nome, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(LOG) + "\n")
    return nome


def main() -> None:
    log(f"gera_buchi_spot.py  --  {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}")
    versoes = {
        "spot_python": spot.version(),
        "ltl2tgba": subprocess.run(["ltl2tgba", "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "autfilt": subprocess.run(["autfilt", "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "python": sys.version.split()[0],
        "plataforma": platform.platform(),
        "imagem_docker": os.environ.get("IMAGEM_DOCKER", "(nao informada)"),
    }
    for k, v in versoes.items():
        log(f"versao {k}: {v}")
    log(f"sha256 deste script: {sha256(open(__file__, encoding='utf-8').read())}")

    # ---------------- 1. traducao ----------------
    log("\n== 1. traducao LTL -> Buchi (Spot)")
    hoa = roda(CMD_TRADUZ)
    with open(os.path.join(AQUI, "negphi_spot.hoa"), "w", encoding="utf-8", newline="\n") as f:
        f.write(hoa)
    log(f"sha256(negphi_spot.hoa) = {sha256(hoa)}")
    A = spot.automaton(hoa)
    n = A.num_states()
    if A.acc().num_sets() != 1 or not A.prop_state_acc().is_true():
        falha("o automato nao e de Buchi com aceitacao por estado (o monitor em C supoe isso)")
    log(f"estados: {n}, inicial: {A.get_init_state_number()}, aceitacao: {A.get_acceptance()}")

    # ---------------- 2. provas ----------------
    log("\n== 2. provas de equivalencia de linguagem (decisao exata)")
    f_phi, f_neg, f_txt = spot.formula(PHI), spot.formula(NEG_SINTATICA), spot.formula(NEG_TEXTO)
    A_neg_formula = spot.translate(f_neg, "BA")
    A_phi = spot.translate(f_phi, "BA")
    manual = spot.automaton(os.path.join(AQUI, "manual.hoa"))
    provas = {}
    provas["a_negacao_do_texto_igual_a_negacao_sintatica"] = prova(
        f"{NEG_TEXTO} == {NEG_SINTATICA}", spot.are_equivalent(f_txt, f_neg))
    provas["b_spot_igual_a_formula_negphi"] = prova("L(Spot) == L(!phi)", spot.are_equivalent(A, A_neg_formula))
    provas["c_spot_igual_ao_automato_manual_v31"] = prova("L(Spot) == L(manual.hoa)", spot.are_equivalent(A, manual))
    provas["d_spot_inter_phi_vazio"] = prova("L(Spot) x L(phi) = vazio", spot.product(A, A_phi).is_empty())
    log("  conferencia pela linha de comando (autfilt):")
    for alvo in ("manual.hoa",):
        c = roda(["autfilt", "negphi_spot.hoa", f"--equivalent-to={alvo}", "-c"]).strip()
        provas[f"autfilt_equivalente_a_{alvo}"] = prova(f"autfilt negphi_spot.hoa --equivalent-to={alvo} -> {c}", c == "1")

    # ---------------- 3. sucessores por letra e tabelas ----------------
    log("\n== 3. sucessores por letra e tabelas do monitor")
    bdd_ap = {nome: buddy.bdd_ithvar(A.register_ap(nome)) for nome in APS}

    def letra_bdd(l: int):
        b = buddy.bddtrue
        for i, nome in enumerate(APS):
            b &= bdd_ap[nome] if (l >> i) & 1 else buddy.bdd_not(bdd_ap[nome])
        return b

    suc = [[sorted({e.dst for e in A.out(q) if (e.cond & letra_bdd(l)) != buddy.bddfalse}) for l in range(NUM_LETRAS)]
           for q in range(n)]
    aceit = sorted(q for q in range(n) if A.state_is_accepting(q))
    ini = A.get_init_state_number()
    NM = 1 << n

    def delta(S: int, l: int) -> int:
        out = 0
        for q in range(n):
            if S >> q & 1:
                for d in suc[q][l]:
                    out |= 1 << d
        return out

    def a_partir_de(S: int):
        partes = []
        for q in range(n):
            if S >> q & 1:
                c = spot.automaton(A.to_str("hoa"))
                c.set_init_state(q)
                partes.append(c)
        if not partes:
            return None
        r = partes[0]
        for p in partes[1:]:
            r = spot.product_or(r, p)
        return r

    def so_letra(l: int):
        a = spot.make_twa_graph(A.get_dict())
        a.copy_ap_of(A)
        a.set_buchi()
        s = a.new_state()
        a.new_edge(s, s, letra_bdd(l), [0])
        a.set_init_state(s)
        return a

    tab = {"delta": [[delta(S, l) for l in range(NUM_LETRAS)] for S in range(NM)], "stutter": [], "vazio": [], "universal": []}
    for S in range(NM):
        AS = a_partir_de(S)
        if AS is None:                                   # macroestado vazio: nenhuma palavra e aceita
            tab["vazio"].append(1); tab["universal"].append(0); tab["stutter"].append([0] * NUM_LETRAS)
            continue
        tab["vazio"].append(int(AS.is_empty()))
        tab["universal"].append(int(spot.complement(AS).is_empty()))
        tab["stutter"].append([int(not spot.product(AS, so_letra(l)).is_empty()) for l in range(NUM_LETRAS)])
    for k in ("delta", "stutter", "vazio", "universal"):
        log(f"  {k:10s} = {tab[k]}")

    saida = {
        "_leia": "GERADO por buchi_spot/gera_buchi_spot.py com o Spot. NAO EDITAR. Lido por liveness_clp.py e gerar_liveness_clp.py.",
        "phi": PHI, "negacao": NEG_TEXTO, "negacao_sintatica": NEG_SINTATICA,
        "comando": " ".join(CMD_TRADUZ[:-1]) + f" '{NEG_SINTATICA}'",
        "versoes": versoes,
        "gerado_em_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "hoa": hoa, "hoa_sha256": sha256(hoa),
        "num_estados": n, "inicial": ini, "aceitadores": aceit,
        "letra": "ini | fim<<1 | alm<<2", "sucessores": suc,
        "tabelas": tab, "provas": provas,
    }
    with open(os.path.join(AQUI, "buchi_spot.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)
        f.write("\n")
    log(f"\ngravado buchi_spot.json  (sha256 do HOA {saida['hoa_sha256']})")
    log("RESULTADO: automato e tabelas gerados pelo Spot; todas as provas OK")
    print("log:", _grava_log("OK"))


if __name__ == "__main__":
    main()
