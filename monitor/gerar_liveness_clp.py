# -*- coding: utf-8 -*-
"""Gera os cabecalhos C da Fase 6 a partir de liveness_clp.py (nao edite os .h a mao):

    c/clp_grafo.h      grafo de 22 passos, timers (em scans) e arestas -- derivados de plc_model.py + config_receita13.json
    c/buchi_tabelas.h  tabelas pre-calculadas do automato de Buchi da negacao (delta, stutter-accept, bad/good-prefix)

    python gerar_liveness_clp.py            # grava
    python gerar_liveness_clp.py --confere  # sai com erro se os .h gravados estiverem desatualizados
"""
import os
import sys

import liveness_clp as L
import plc_model as plc

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDAS = {"clp_grafo.h": None, "buchi_tabelas.h": None}


def _arr2(nome, m):
    linhas = ",\n".join("    {" + ", ".join(str(x) for x in r) + "}" for r in m)
    return f"static const int {nome}[{len(m)}][{len(m[0])}] = {{\n{linhas}\n}};\n"


def gera_grafo() -> str:
    P = plc.PASSOS
    o = []
    o.append("/* clp_grafo.h -- GERADO por gerar_liveness_clp.py a partir de plc_model.py + config_receita13.json. NAO EDITAR.\n"
             " * Modelo do CLP (circuito frontal A0) para a Fase 6: 22 passos, tipo de cada um, timers em scans e as arestas do grafo.\n"
             f" * 1 scan = {L.QUANTUM_S:g} s de tempo real (abstracao de tempo, decisao nossa). Premissa F1: liberacao do vacuo em P42 chega em ate "
             f"{L.W_P42} scans (o CLP nao limita P42). */\n"
             "#ifndef CLP_GRAFO_H\n#define CLP_GRAFO_H\n")
    o.append(f"#define NPASSOS {len(P)}\n#define CLP_W_P42 {L.W_P42}\n#define CLP_TCAP {L.TCAP}\n")
    o.append("/* indice denso de cada passo (igual a plc_model.IDX) */")
    for i, p in enumerate(P):
        o.append(f"#define I_P{p} {i}")
    o.append("")
    o.append("/* tipos: 0 espera sem timer, 1 timer fixo, 2 teste cronometrado, 3 condicao com timeout, 4 nunca ativado */")
    o.append("static const int CLP_PASSO[NPASSOS] = {" + ", ".join(str(p) for p in P) + "};")
    o.append("static const int CLP_TIPO[NPASSOS]  = {" + ", ".join(str(L.TIPO[p]) for p in P) + "};")
    o.append("/* T em scans (0 = sem timer). Passo com timer sai no scan em que 'scans no passo' chega a T */")
    o.append("static const int CLP_T[NPASSOS]     = {" + ", ".join(str(L.TEMPO.get(p, 0)) for p in P) + "};")
    o.append("")
    o.append(f"#define CLP_NARESTAS {len(L.ARESTAS)}")
    o.append("/* arestas do circuito frontal: nominais (tipo 0) e de desvio (tipo 1) -- plc_model.ARESTAS_NOMINAIS / ARESTAS_DESVIO */")
    o.append("static const int CLP_DE[CLP_NARESTAS]   = {" + ", ".join(str(plc.IDX[a]) for a, _, _ in L.ARESTAS) + "};")
    o.append("static const int CLP_PARA[CLP_NARESTAS] = {" + ", ".join(str(plc.IDX[b]) for _, b, _ in L.ARESTAS) + "};")
    o.append("static const int CLP_ATIPO[CLP_NARESTAS] = {" + ", ".join(str(t) for _, _, t in L.ARESTAS) + "};")
    o.append("/* T de cada passo com timer, como constante (o ESBMC resolve bem constantes; indexar um vetor com o passo simbolico vira\n"
             " * teoria de arrays e a prova fica lenta -- ver docs/liveness_clp.md, secao de desempenho) */")
    for p in P:
        if p in L.TEMPO:
            o.append(f"#define T_P{p} {L.TEMPO[p]}")
    o.append("")
    o.append("/* aresta (p -> novo) existe? Mascara de destinos por passo de origem, consultada sem vetor: bit `novo` da mascara de `p` */")
    o.append("static int clp_adj(int p, int novo)\n{\n    unsigned int m = 0u;\n    switch (p) {")
    for p in P:
        m = 0
        for a, b, _ in L.ARESTAS:
            if a == p:
                m |= 1 << plc.IDX[b]
        if m:
            o.append(f"    case I_P{p}: m = 0x{m:06x}u; break;")
    o.append("    default: break;\n    }\n    return (int)((m >> novo) & 1u);\n}\n")
    o.append("#endif /* CLP_GRAFO_H */\n")
    return "\n".join(o)


def gera_buchi() -> str:
    T = L.TAB
    o = []
    o.append("/* buchi_tabelas.h -- GERADO por gerar_liveness_clp.py a partir de liveness_clp.py. NAO EDITAR.\n"
             f" * Propriedade:  phi = {L.FORMULA}      negacao: {L.FORMULA_NEG}\n"
             " * Automato de Buchi da negacao (2 estados; q1 aceitador; feito a mao e validado por forca bruta -- ver tests/test_liveness_clp.py):\n"
             " *     q0 --true--> q0          q0 --(ini & !fim & !alm)--> q1          q1 --(!fim & !alm)--> q1\n"
             " * Macroestado S = conjunto de estados do automato (bit0 = q0, bit1 = q1). Letra = ini | fim<<1 | alm<<2.\n"
             " *   BUCHI_DELTA[S][l]     proximo macroestado\n"
             " *   BUCHI_STUTTER[S][l]   S . l^omega e aceita?  (1 => phi violada se o estado atual se repetir: bottom-p)\n"
             " *   BUCHI_VAZIO[S]        linguagem vazia = BAD PREFIX de !phi  => phi satisfeita definitivamente (top)\n"
             " *   BUCHI_UNIVERSAL[S]    linguagem = tudo = GOOD PREFIX de !phi => phi violada definitivamente (bottom) */\n"
             "#ifndef BUCHI_TABELAS_H\n#define BUCHI_TABELAS_H\n")
    o.append(f"#define BUCHI_NS {L.NUM_MACRO}\n#define BUCHI_NL {L.NUM_LETRAS}\n#define BUCHI_S0 {L.S0}\n")
    o.append(_arr2("BUCHI_DELTA", T["delta"]))
    o.append(_arr2("BUCHI_STUTTER", T["stutter"]))
    o.append("static const int BUCHI_VAZIO[BUCHI_NS]     = {" + ", ".join(str(x) for x in T["vazio"]) + "};")
    o.append("static const int BUCHI_UNIVERSAL[BUCHI_NS] = {" + ", ".join(str(x) for x in T["universal"]) + "};")
    o.append("\n/* Mesmas tabelas EMPACOTADAS em constantes inteiras (o monitor usa estas: o ESBMC resolve deslocamento de bits bem mais\n"
             " * rapido que vetor indexado por valor simbolico). DELTA: 2 bits por entrada, bit 2*(S*8+l); STUTTER: 1 bit, bit S*8+l;\n"
             " * VAZIO/UNIVERSAL: 1 bit, bit S. Conferido contra as tabelas acima em tests/test_liveness_clp.py. */")
    dp = sum(T["delta"][S][l] << (2 * (S * L.NUM_LETRAS + l)) for S in range(L.NUM_MACRO) for l in range(L.NUM_LETRAS))
    sp = sum(T["stutter"][S][l] << (S * L.NUM_LETRAS + l) for S in range(L.NUM_MACRO) for l in range(L.NUM_LETRAS))
    vp = sum(T["vazio"][S] << S for S in range(L.NUM_MACRO))
    up = sum(T["universal"][S] << S for S in range(L.NUM_MACRO))
    o.append(f"#define BUCHI_DELTA_PACK   0x{dp:016x}ULL\n#define BUCHI_STUTTER_PACK 0x{sp:08x}ULL\n"
             f"#define BUCHI_VAZIO_PACK   0x{vp:x}ULL\n#define BUCHI_UNIVERSAL_PACK 0x{up:x}ULL")
    o.append("#define BUCHI_DELTA_AT(S, l)   ((int)((BUCHI_DELTA_PACK >> (2 * ((S) * 8 + (l)))) & 3ULL))\n"
             "#define BUCHI_STUTTER_AT(S, l) ((int)((BUCHI_STUTTER_PACK >> ((S) * 8 + (l))) & 1ULL))\n"
             "#define BUCHI_VAZIO_AT(S)      ((int)((BUCHI_VAZIO_PACK >> (S)) & 1ULL))\n"
             "#define BUCHI_UNIVERSAL_AT(S)  ((int)((BUCHI_UNIVERSAL_PACK >> (S)) & 1ULL))")
    o.append("\n#endif /* BUCHI_TABELAS_H */\n")
    return "\n".join(o)


def main():
    textos = {"clp_grafo.h": gera_grafo(), "buchi_tabelas.h": gera_buchi()}
    if "--confere" in sys.argv:
        ruins = []
        for nome, txt in textos.items():
            p = os.path.join(AQUI, "c", nome)
            atual = open(p, encoding="utf-8", newline="").read() if os.path.isfile(p) else ""
            if atual != txt:
                ruins.append(nome)
        sys.exit(0 if not ruins else f"desatualizado: {ruins} -- rode python gerar_liveness_clp.py")
    for nome, txt in textos.items():
        with open(os.path.join(AQUI, "c", nome), "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
        print("gravado: c/" + nome)


if __name__ == "__main__":
    main()
