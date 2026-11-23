# -*- coding: utf-8 -*-
"""
adaptador_db62.py -- item 11: leitura PASSIVA e SOMENTE LEITURA do DB62 (`DV_PLC_PC`) do CLP S7-1200 por S7, gravando as trocas de passo e de status com horario em CSV
no formato do `Evento(t, tipo, valor, passo)` do online_monitor.py.

*** PRONTO, MAS NAO EXECUTADO NA PLANTA. Depende de autorizacao da planta (e do fabricante) para abrir uma conexao S7 com o CLP. ***
Nenhum teste deste projeto toca a rede: os testes usam um CLP FALSO em memoria (`ClpFalso`).

Enderecos (do programa do CLP, plc_model.py): frontal (A0): `pc_PASSO_1` = DB62.DBW56, `pc_STATUS_1` = DB62.DBW58; traseira (A1): DBW110 e DBW112.
O passo e publicado com atraso de ate ~1 s (TMR_DV_PASSO_DELAY): o horario gravado e o da LEITURA, nao o da troca real (ver plc_model.ATRASO_PUBLICACAO_S).

GARANTIAS DE SOMENTE LEITURA (em camadas):
  1. A conexao so existe dentro de `ClienteSomenteLeitura`, que expoe apenas connect/disconnect/db_read. Qualquer outro metodo (db_write, write_area, plc_stop, ...)
     levanta `PermissaoNegada` -- inclusive atributos desconhecidos (lista branca, nao lista negra).
  2. O script recusa rodar sem `--autorizado-pela-planta` E sem a variavel de ambiente `RV_AUTORIZACAO_PLANTA=sim`.
  3. Nao ha nenhuma chamada de escrita neste arquivo (`tests/test_adaptador_db62.py` confere o texto do fonte).
  4. O codigo nao muda o modo do CLP, nao le/escreve blocos alem do DB62, e le so os bytes dos dois words por circuito.

Uso (SO apos autorizacao):
    pip install python-snap7
    set RV_AUTORIZACAO_PLANTA=sim
    python adaptador_db62.py --ip 192.168.0.1 --rack 0 --slot 1 --circuito frontal --saida passos_frontal.csv --autorizado-pela-planta
O CSV (;) tem: t (s desde o inicio), tipo (passo|status), valor, passo (vazio), iso (horario local, so para conferencia).
"""
from __future__ import annotations

import argparse
import csv
import os
import struct
import sys
import time
from datetime import datetime

DB = 62
ENDERECOS = {   # circuito -> (offset do WORD do passo, offset do WORD do status) dentro do DB62
    "frontal": (56, 58),
    "traseira": (110, 112),
}
PERMITIDOS = frozenset({"connect", "disconnect", "get_connected", "db_read"})


class PermissaoNegada(RuntimeError):
    pass


class ClienteSomenteLeitura:
    """Proxy com LISTA BRANCA de metodos. Envolve o cliente real (snap7.client.Client) ou o falso dos testes."""

    def __init__(self, cliente):
        object.__setattr__(self, "_c", cliente)

    def __getattr__(self, nome):
        if nome not in PERMITIDOS:
            raise PermissaoNegada(f"operacao '{nome}' bloqueada: este adaptador so le (permitidos: {sorted(PERMITIDOS)})")
        return getattr(object.__getattribute__(self, "_c"), nome)

    def __setattr__(self, nome, valor):
        raise PermissaoNegada("o cliente somente-leitura nao aceita atribuicoes")


def le_word(cli, offset):
    """Le 2 bytes (um WORD, big-endian, sem sinal) do DB62 em `offset`. Unica chamada de acesso ao CLP."""
    return struct.unpack(">H", bytes(cli.db_read(DB, offset, 2)))[0]


def varre(cli, circuito, saida_csv, periodo_s=0.2, duracao_s=None, relogio=time.monotonic, dorme=time.sleep, agora_iso=lambda: datetime.now().isoformat(timespec="milliseconds")):
    """Le passo e status a cada `periodo_s`; grava uma linha quando algum dos dois MUDA (e a primeira leitura). Para apos `duracao_s` (None = ate Ctrl+C)."""
    off_passo, off_status = ENDERECOS[circuito]
    t0 = relogio()
    ultimo = {"passo": None, "status": None}
    n = 0
    novo = not os.path.exists(saida_csv)
    with open(saida_csv, "a", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, delimiter=";")
        if novo:
            wr.writerow(["t", "tipo", "valor", "passo", "iso"])
        try:
            while duracao_s is None or relogio() - t0 < duracao_s:
                t = relogio() - t0
                for tipo, off in (("passo", off_passo), ("status", off_status)):
                    v = le_word(cli, off)
                    if v != ultimo[tipo]:
                        wr.writerow([f"{t:.3f}", tipo, v, "", agora_iso()])
                        f.flush()
                        ultimo[tipo] = v
                        n += 1
                dorme(periodo_s)
        except KeyboardInterrupt:
            pass
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", required=True)
    ap.add_argument("--rack", type=int, default=0)
    ap.add_argument("--slot", type=int, default=1)
    ap.add_argument("--circuito", choices=sorted(ENDERECOS), required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--periodo", type=float, default=0.2, help="periodo de leitura em s (default 0,2; o CLP so publica a cada ~1 s)")
    ap.add_argument("--duracao", type=float, default=None, help="duracao em s (default: ate Ctrl+C)")
    ap.add_argument("--autorizado-pela-planta", action="store_true", help="declara que a planta autorizou a conexao S7 de leitura")
    args = ap.parse_args()
    if not args.autorizado_pela_planta or os.environ.get("RV_AUTORIZACAO_PLANTA", "").lower() != "sim":
        sys.exit("RECUSADO: sem autorizacao da planta. Passe --autorizado-pela-planta e defina RV_AUTORIZACAO_PLANTA=sim (so depois de autorizado).")
    try:
        import snap7
    except ImportError:
        sys.exit("ERRO: instale python-snap7 (pip install python-snap7).")
    cli = ClienteSomenteLeitura(snap7.client.Client())
    cli.connect(args.ip, args.rack, args.slot)
    try:
        n = varre(cli, args.circuito, args.saida, args.periodo, args.duracao)
        print(f"{n} mudancas gravadas em {args.saida}")
    finally:
        cli.disconnect()


if __name__ == "__main__":
    main()
