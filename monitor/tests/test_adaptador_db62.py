# -*- coding: utf-8 -*-
"""Testes do adaptador do DB62 com um CLP FALSO em memoria (nenhum acesso a rede). Rodar: python tests/test_adaptador_db62.py"""
import os
import struct
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import adaptador_db62 as ad  # noqa: E402


class ClpFalso:
    """Imita snap7.client.Client: guarda o DB62 em memoria, registra chamadas e TEM metodos de escrita (para provar que o proxy os bloqueia)."""

    def __init__(self, roteiro):
        self.db = bytearray(256)
        self.roteiro = list(roteiro)      # lista de (passo_A0, status_A0) lidos em sequencia
        self.chamadas = []
        self.escritas = 0

    def connect(self, ip, rack, slot):
        self.chamadas.append(("connect", ip))

    def disconnect(self):
        self.chamadas.append(("disconnect",))

    def get_connected(self):
        return True

    def db_read(self, db, inicio, tamanho):
        self.chamadas.append(("db_read", db, inicio, tamanho))
        if inicio == 56 and self.roteiro:
            passo, status = self.roteiro[0]
            self.db[56:58] = struct.pack(">H", passo)
            self.db[58:60] = struct.pack(">H", status)
        elif inicio == 58 and self.roteiro:
            self.roteiro.pop(0)           # avanca depois de ler o status (2a leitura de cada varredura)
        return bytes(self.db[inicio:inicio + tamanho])

    def db_write(self, *a, **k):
        self.escritas += 1

    def write_area(self, *a, **k):
        self.escritas += 1

    def plc_stop(self):
        self.escritas += 1


def test_bloqueio_de_escrita():
    falso = ClpFalso([])
    cli = ad.ClienteSomenteLeitura(falso)
    for nome in ("db_write", "write_area", "plc_stop", "plc_cold_start", "qualquer_coisa", "set_connection_params"):
        try:
            getattr(cli, nome)()
            raise AssertionError(f"{nome} deveria ter sido bloqueado")
        except ad.PermissaoNegada:
            pass
    try:
        cli.db_write = 1
        raise AssertionError("atribuicao deveria ter sido bloqueada")
    except ad.PermissaoNegada:
        pass
    assert falso.escritas == 0


def test_varredura_grava_so_mudancas():
    roteiro = [(10, 0), (10, 0), (15, 1), (15, 1), (20, 1), (20, 2)]
    falso = ClpFalso(roteiro)
    cli = ad.ClienteSomenteLeitura(falso)
    relogio = iter(i * 0.2 for i in range(1000))
    saida = os.path.join(tempfile.mkdtemp(), "p.csv")
    ad.varre(cli, "frontal", saida, periodo_s=0.2, duracao_s=4.0, relogio=lambda: next(relogio), dorme=lambda s: None,
             agora_iso=lambda: "2026-01-01T00:00:00.000")
    linhas = open(saida, encoding="utf-8").read().strip().splitlines()
    assert linhas[0] == "t;tipo;valor;passo;iso", linhas[0]
    tipos_valores = [(l.split(";")[1], l.split(";")[2]) for l in linhas[1:]]
    assert tipos_valores[:2] == [("passo", "10"), ("status", "0")], tipos_valores
    assert ("passo", "15") in tipos_valores and ("passo", "20") in tipos_valores and ("status", "2") in tipos_valores, tipos_valores
    assert len(tipos_valores) == len(set(tipos_valores)), tipos_valores      # valores repetidos nao geram linha
    assert falso.escritas == 0
    assert {c[2] for c in falso.chamadas if c[0] == "db_read"} <= {56, 58}   # so os dois words do circuito frontal
    assert {c[1] for c in falso.chamadas if c[0] == "db_read"} == {62}


def test_recusa_sem_autorizacao():
    r = subprocess.run([sys.executable, os.path.join(AQUI, "..", "adaptador_db62.py"), "--ip", "0.0.0.0", "--circuito", "frontal",
                        "--saida", os.path.join(tempfile.mkdtemp(), "x.csv")],
                       capture_output=True, text=True, env={**os.environ, "RV_AUTORIZACAO_PLANTA": ""})
    assert r.returncode != 0 and "RECUSADO" in (r.stdout + r.stderr), (r.stdout, r.stderr)


def test_fonte_sem_chamada_de_escrita():
    fonte = open(os.path.join(AQUI, "..", "adaptador_db62.py"), encoding="utf-8").read()
    for proibido in (".db_write(", ".write_area(", ".plc_stop(", ".plc_cold_start(", ".plc_hot_start(", ".as_db_write(", ".db_fill("):
        assert proibido not in fonte, proibido


if __name__ == "__main__":
    ok = True
    for f in (test_bloqueio_de_escrita, test_varredura_grava_so_mudancas, test_recusa_sem_autorizacao, test_fonte_sem_chamada_de_escrita):
        try:
            f()
            print("OK   ", f.__name__)
        except Exception as e:  # noqa: BLE001
            ok = False
            print("FALHA", f.__name__, repr(e)[:400])
    sys.exit(0 if ok else 1)
