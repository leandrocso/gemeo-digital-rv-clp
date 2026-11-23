# -*- coding: utf-8 -*-
"""
gerar_dados_sinteticos.py -- item 7 (v19): gera um dump SINTETICO no formato do mysqldump do banco da maquina, para rodar o monitor e as validacoes
SEM dados reais.

O que reproduz (so a ESTRUTURA e distribuicoes plausiveis, nada copiado do banco real):
  tab_falhas_processo     catalogo de falhas dos 3 processos (1 = circuito dianteiro, 2 = traseiro, 3 = embreagem), com as convencoes que os scripts usam:
                          "SEM FALHAS" por processo, codigos 20-22, 30-32, 50-52, 60-62, 70-72, 80-83, 90-92, "PROCESSO INTERROMPIDO" (final 2) e 102 (nivelamento)
  tab_receita             nomes das receitas (13 = "receita A", 39 = "receita B")
  tab_receita_parametros  revisoes das receitas 13 ("receita A") e 39 ("receita B"), com o campo PARAMETROS no formato {P20_MIN_1=R:1,00}...
  tab_resultados          ciclos por circuito: valores de processo por fase, tempo de teste, rotulo do controlador, revisao vigente na data
Os limites das receitas, as taxas de falha e as distribuicoes abaixo sao INVENTADOS (ver PERFIL): servem para exercitar o codigo, nao para estimar nada da maquina.
Nenhum operador, produto (VIN), turno, empresa ou fornecedor: ID_OPERADOR = 1 e ID_PRODUTO = sequencial.

Uso:  python gerar_dados_sinteticos.py [--saida dump_sintetico.sql] [--ciclos 2500] [--semente 20261105]
Depois:  python validar_dados_reais.py --sql dump_sintetico.sql --id-receita 13        (e --id-receita 39)
"""
from __future__ import annotations

import argparse
import datetime
import random

# --------------------------------------------------------------------------- catalogo de falhas
CODIGOS = [20, 21, 22, 30, 31, 32, 50, 51, 52, 60, 61, 62, 70, 71, 72, 80, 81, 82, 83, 90, 91, 92]   # 22 codigos por processo (IDs base+1 .. base+22)
BASE = {"1": 0, "2": 40, "3": 80}                                                                       # ID_FALHA "sem falha" = base; nivelamento = base + 30
FASE_DO_CODIGO = {20: "PRESSURIZACAO", 30: "TESTE DE PRESSAO", 50: "EVACUACAO", 60: "TESTE DE VACUO", 70: "SEGUNDO VACUO", 80: "CARGA", 90: "TESTE HIDRAULICO"}


def descricao(codigo: int) -> str:
    fase = FASE_DO_CODIGO[codigo // 10 * 10]
    return {0: f"FALHA NA {fase} - VALOR MINIMO NAO ATINGIDO", 1: f"FALHA NA {fase} - VALOR MAXIMO ATINGIDO",
            2: f"FALHA NA {fase} - PROCESSO INTERROMPIDO", 3: f"FALHA NA {fase} - TEMPO EXCEDIDO"}[codigo % 10]


def catalogo():
    linhas = []
    for proc, base in BASE.items():
        linhas.append((base, "SEM FALHAS", "SEM FALHAS", proc, 0))
        for k, cod in enumerate(CODIGOS, 1):
            linhas.append((base + k, descricao(cod), "Verificar a receita e o equipamento.", proc, cod))
        linhas.append((base + 30, "FALHA NIVELAMENTO - PROCESSO INTERROMPIDO", "Parada no nivelamento.", proc, 102))
    return linhas


def id_falha(proc: str, codigo: int) -> int:
    return BASE[proc] + CODIGOS.index(codigo) + 1


# --------------------------------------------------------------------------- receitas inventadas
# fase -> (min, max, target, tempo); None = nao se aplica. P70 e P85 ficam desativados.
PERFIL = {
    "13": {"1": {"P20": (2.0, 4.0, 3.0, 10), "P30": (None, None, 0.60, 5), "P50": (0.5, 5.0, 2.0, 90), "P60": (None, None, 0.50, 5),
                 "P80": (40.0, 160.0, 100.0, 45), "P90": (1.0, 4.0, 2.5, 3), "P100": (0.5, 6.0, 3.0, 6000)},
           "2": {"P20": (1.5, 3.5, 2.5, 10), "P30": (None, None, 0.50, 5), "P50": (0.4, 4.0, 1.5, 90), "P60": (None, None, 0.40, 5),
                 "P80": (40.0, 160.0, 100.0, 45), "P90": (0.8, 3.5, 2.0, 3), "P100": (0.5, 6.0, 3.0, 6000)}},
    "39": {"1": {"P20": (1.0, 3.0, 2.0, 15), "P30": (None, None, 0.40, 5), "P50": (0.3, 3.0, 1.5, 60), "P60": (None, None, 0.30, 5),
                 "P80": (60.0, 140.0, 100.0, 30), "P90": (1.0, 3.0, 2.0, 3), "P100": (0.5, 6.0, 3.0, 6000)},
           "2": {"P20": (1.0, 3.0, 2.0, 15), "P30": (None, None, 0.40, 5), "P50": (0.3, 3.0, 1.5, 60), "P60": (None, None, 0.30, 5),
                 "P80": (60.0, 140.0, 100.0, 30), "P90": (1.0, 3.0, 2.0, 3), "P100": (0.5, 6.0, 3.0, 6000)}},
}
NOME_RECEITA = {"13": "RECEITA A", "39": "RECEITA B"}
TAXAS = dict(limite=0.040, parada=0.030, cruzada=0.0015, abortado=0.002, invalido=0.001, lento=0.012)     # por ciclo; inventadas


def f2(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def blob(proc: str, perfil: dict, deriva: float, tempo50: int) -> str:
    s = []
    for fase in ("P20", "P30", "P50", "P60", "P70", "P80", "P85", "P90", "P100"):
        p = perfil.get(fase)
        if p is None:
            s.append(f"{{{fase}_ATIVO_{proc}=B:0}}")
            continue
        mn, mx, tg, tp = p
        s.append(f"{{{fase}_ATIVO_{proc}=B:1}}")
        if mn is not None:
            s.append(f"{{{fase}_MIN_{proc}=R:{f2(mn * (1 + deriva))}}}")
        s.append(f"{{{fase}_TARGET_{proc}=R:{f2(tg * (1 + deriva))}}}")
        if mx is not None:
            s.append(f"{{{fase}_MAX_{proc}=R:{f2(mx * (1 + deriva))}}}")
        s.append(f"{{{fase}_TEMPO_{proc}=I:{tempo50 if fase == 'P50' else tp}}}")
    return "".join(s)


def q(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", default="dump_sintetico.sql")
    ap.add_argument("--ciclos", type=int, default=2500, help="ciclos por circuito e por receita (default 2500)")
    ap.add_argument("--semente", type=int, default=20261105)
    ap.add_argument("--revisoes", type=int, default=12, help="revisoes por circuito e receita")
    a = ap.parse_args()
    rng = random.Random(a.semente)
    t0, t1 = datetime.datetime(2022, 2, 1), datetime.datetime(2026, 9, 28)
    span = (t1 - t0).total_seconds()

    rev_linhas, rev_por = [], {}              # rev_por[(receita, proc)] = [(data_inicio, id_rev)]
    id_rev = 1000
    for receita, porproc in PERFIL.items():
        for proc, perfil in porproc.items():
            ini = sorted(t0 + datetime.timedelta(seconds=rng.uniform(0, span * 0.85)) for _ in range(a.revisoes - 1))
            ini = [t0] + ini
            lst = []
            for k, d in enumerate(ini):
                id_rev += 1
                deriva = rng.choice([-0.05, -0.02, 0.0, 0.0, 0.02, 0.05])
                tempo50 = rng.choice([60, 90, 120])
                ativo = 1 if k == len(ini) - 1 else 0
                rev_linhas.append((id_rev, int(receita), int(proc), blob(proc, perfil, deriva, tempo50), ativo))
                lst.append((d, id_rev, perfil, deriva))
            rev_por[(receita, proc)] = lst

    res, rid = [], 0
    pid = 100000
    for receita, porproc in PERFIL.items():
        for proc in ("1", "2"):
            lst = rev_por[(receita, proc)]
            datas = sorted(t0 + datetime.timedelta(seconds=rng.uniform(0, span)) for _ in range(a.ciclos))
            for d in datas:
                vig = [x for x in lst if x[0] <= d][-1]
                _d0, idr, perfil, deriva = vig
                lim = {f: tuple((v * (1 + deriva) if (v is not None and k < 3) else v) for k, v in enumerate(p)) for f, p in perfil.items()}
                rid += 1
                pid += 1
                u = rng.random()
                sufixo = f"_{proc}"
                pv = {}
                for fase in ("P20", "P50", "P80", "P90"):
                    mn, mx, _tg, _tp = lim[fase]
                    larg = mx - mn
                    pv[fase] = min(mx - 0.01 * larg, max(mn + 0.01 * larg, mn + larg * (0.5 + 0.12 * rng.gauss(0, 1))))
                pv["P30"] = lim["P30"][2] * rng.uniform(-0.02, 0.8)
                pv["P60"] = lim["P60"][2] * rng.uniform(-0.02, 0.8)
                pv["P70"] = pv["P50"] + abs(rng.gauss(0, 0.05))
                pv["P85"] = pv["P80"]
                tempo = max(120, round(rng.gauss(190, 20)))
                falha, status = BASE[proc], 3
                t = TAXAS
                if u < t["limite"]:                                                  # falha de limite em uma fase
                    fase = rng.choice(["P20", "P50", "P80", "P90", "P30", "P60"])
                    if fase in ("P30", "P60"):
                        pv[fase] = lim[fase][2] * rng.uniform(1.05, 3.0)
                        cod = {"P30": 31, "P60": 61}[fase]
                    else:
                        mn, mx, _tg, _tp = lim[fase]
                        if rng.random() < 0.5:
                            pv[fase] = mn - (mx - mn) * rng.uniform(0.05, 0.5)
                            cod = int(fase[1:]) + 0
                        else:
                            pv[fase] = mx + (mx - mn) * rng.uniform(0.0, 0.5)
                            cod = int(fase[1:]) + 1
                        if cod not in CODIGOS:
                            cod = {50: 51, 80: 81, 90: 91, 20: 21}.get(cod, 21)
                    falha, status = id_falha(proc, cod), 2
                elif u < t["limite"] + t["parada"]:                                  # parada do operador
                    cod = rng.choice([22, 32, 52, 62, 72, 82, 92, 102])
                    corte = {22: "P20", 32: "P30", 52: "P50", 62: "P60", 72: "P70", 82: "P80", 92: "P90", 102: "P90"}[cod]
                    ordem = ["P20", "P30", "P50", "P60", "P70", "P80", "P85", "P90"]
                    for f in ordem[ordem.index(corte) + (0 if cod != 102 else 1):]:
                        pv[f] = 0.0
                    falha = BASE[proc] + 30 if cod == 102 else id_falha(proc, cod)
                    status, tempo = 1, rng.randint(40, 150)
                elif u < t["limite"] + t["parada"] + t["cruzada"]:                   # rotulagem cruzada
                    falha = BASE["2" if proc == "1" else "1"]
                elif u < t["limite"] + t["parada"] + t["cruzada"] + t["abortado"]:   # abortado, registrado como aprovado
                    for f in ("P50", "P60", "P80", "P85", "P90"):
                        pv[f] = 0.0
                    tempo = rng.randint(30, 100)
                elif u < t["limite"] + t["parada"] + t["cruzada"] + t["abortado"] + t["invalido"]:
                    tempo = -1
                elif u < t["limite"] + t["parada"] + t["cruzada"] + t["abortado"] + t["invalido"] + t["lento"]:
                    tempo = rng.randint(290, 600)
                valores = "".join(f"{{{f}_PV{sufixo}=R:{f2(v)}}}" for f, v in pv.items())
                res.append((rid, pid, int(proc), int(receita), idr, 1, falha, valores, status, 1, tempo, d.strftime("%Y-%m-%d %H:%M:%S"), 0))
    res.sort(key=lambda r: r[11])
    res = [(i + 1,) + r[1:] for i, r in enumerate(res)]

    def tupla(campos):
        return "(" + ",".join(q(c) if isinstance(c, str) else repr(c) if isinstance(c, float) else str(c) for c in campos) + ")"

    out = ["-- Dump SINTETICO (gerar_dados_sinteticos.py): dados inventados, formato mysqldump. Nao contem dado real.", ""]

    def tabela(nome, ddl, linhas):
        out.extend([f"DROP TABLE IF EXISTS `{nome}`;", ddl, "", f"LOCK TABLES `{nome}` WRITE;", f"/*!40000 ALTER TABLE `{nome}` DISABLE KEYS */;"])
        for i in range(0, len(linhas), 500):
            out.append(f"INSERT INTO `{nome}` VALUES " + ",".join(tupla(c) for c in linhas[i:i + 500]) + ";")
        out.extend([f"/*!40000 ALTER TABLE `{nome}` ENABLE KEYS */;", "UNLOCK TABLES;", ""])

    tabela("tab_falhas_processo",
           "CREATE TABLE `tab_falhas_processo` (`ID_FALHA_PROCESSO` bigint(20) unsigned NOT NULL, `DESCRICAO` varchar(1000) NOT NULL, `TROUBLESHOOT` varchar(1000) NOT NULL, "
           "`ID_PROCESSO` varchar(45) NOT NULL, `CODIGO` int(11) NOT NULL DEFAULT '0', PRIMARY KEY (`ID_FALHA_PROCESSO`));", catalogo())
    tabela("tab_receita",
           "CREATE TABLE `tab_receita` (`ID_RECEITA` bigint(20) unsigned NOT NULL, `NOME` varchar(100) NOT NULL, PRIMARY KEY (`ID_RECEITA`));",
           [(13, "RECEITA A"), (39, "RECEITA B")])
    tabela("tab_receita_parametros",
           "CREATE TABLE `tab_receita_parametros` (`ID_RECEITA_PARAMETRO` bigint(20) unsigned NOT NULL, `ID_RECEITA` bigint(20) NOT NULL, `ID_PROCESSO` bigint(20) NOT NULL, "
           "`PARAMETROS` longtext NOT NULL, `ATIVO` tinyint(4) NOT NULL, PRIMARY KEY (`ID_RECEITA_PARAMETRO`));", rev_linhas)
    tabela("tab_resultados",
           "CREATE TABLE `tab_resultados` (`ID_RESULTADO` bigint(20) NOT NULL, `ID_PRODUTO` bigint(20) NOT NULL, `ID_PROCESSO` bigint(20) NOT NULL, `ID_RECEITA` bigint(20) NOT NULL, "
           "`ID_PARAMETRO` bigint(20) NOT NULL, `ID_OPERADOR` bigint(20) NOT NULL, `ID_FALHA` bigint(20) NOT NULL, `VALORES` longtext NOT NULL, `STATUS` tinyint(4) NOT NULL, "
           "`MODO_OPERACAO` tinyint(4) NOT NULL, `TEMPOTESTE` int(11) NOT NULL, `DATAHORATESTE` datetime NOT NULL, `CFV` double NOT NULL DEFAULT '0', PRIMARY KEY (`ID_RESULTADO`));", res)
    with open(a.saida, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print(f"{a.saida}: {len(res)} ciclos ({a.ciclos} por circuito e receita), {len(rev_linhas)} revisoes, {len(catalogo())} falhas; semente {a.semente}")


if __name__ == "__main__":
    main()
