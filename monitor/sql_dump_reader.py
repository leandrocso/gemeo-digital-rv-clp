"""
sql_dump_reader.py -- Leitor generico de dumps mysqldump (formato extended-insert).

Este modulo NAO faz parte do monitor em si -- e a "ponte" entre o banco real
da maquina (dump_sintetico.sql, um dump completo do MySQL, ~64 MB) e o formato de
trace que o monitor entende. Ele existe porque `tab_resultados` e
`tab_receita_parametros` usam INSERT com varias tuplas por linha (formato
"extended insert" do mysqldump: `INSERT INTO t VALUES (...),(...),(...);`),
e cada linha pode ter mais de 1 MB -- nao da pra usar um parser de SQL
genérico "de brincadeira" nem carregar tudo em memoria de uma vez sem
cuidado.

O parser abaixo NAO usa nenhuma biblioteca de banco de dados -- so string
scanning, respeitando aspas e escapes (`\\'`, `\\\\`) do jeito que o
mysqldump grava. E propositalmente tolerante: se um campo nao bate com o
padrao esperado, ele simplesmente devolve a string bruta.

Uso tipico (uma tabela so, script pequeno):
    tabela = ler_tabela(caminho_sql, "tab_resultados")   # lista de listas de str
    tabela_filtrada = ler_tabela(caminho_sql, "tab_resultados",
                                  filtro=lambda campos: campos[3] == "13")

Uso recomendado quando se le VARIAS tabelas do MESMO dump num script (ex.
validar_dados_reais.py le tab_falhas_processo + tab_receita_parametros +
tab_resultados): abrir um DumpFile UMA VEZ e reusar -- evita reler o arquivo
inteiro do disco (pode ter dezenas de MB) uma vez por tabela.
    dump = DumpFile(caminho_sql)
    falhas = dump.ler_tabela("tab_falhas_processo")
    resultados = dump.ler_tabela("tab_resultados", filtro=lambda c: c[3] == "13")
"""

from __future__ import annotations

QUOTE = "'"
BACKSLASH = "\\"


def _encontra_bloco(linhas: list[str], nome_tabela: str) -> tuple[int, int] | tuple[None, None]:
    """Acha o intervalo [inicio, fim) de linhas entre a linha "LOCK TABLES"
    da tabela `nome_tabela` e o "UNLOCK TABLES" que fecha esse bloco de dump."""
    inicio = fim = None
    marca_lock = f"LOCK TABLES `{nome_tabela}`"
    for i, linha in enumerate(linhas):
        if linha.startswith(marca_lock):
            inicio = i
        if inicio is not None and linha.startswith("UNLOCK TABLES") and fim is None and i > inicio:
            fim = i
            break
    if inicio is None or fim is None:
        return None, None
    return inicio, fim


def _tuplas_da_linha(linha: str):
    """Extrai cada tupla `(...)` de uma linha `INSERT INTO t VALUES (...),(...);`.

    Gera (yield) uma lista de strings por tupla -- cada string e o campo BRUTO
    (ainda com aspas/escapes, se for string). Respeita aspas simples com
    escape de barra invertida, exatamente como o mysqldump grava.
    """
    marcador = "VALUES "
    pos = linha.find(marcador)
    if pos == -1:
        return
    i = pos + len(marcador)
    n = len(linha)
    while i < n:
        while i < n and linha[i] in " \t\r\n,":
            i += 1
        if i >= n or linha[i] != "(":
            break
        i += 1
        campos = []
        buf = []
        while i < n:
            c = linha[i]
            if c == QUOTE:
                buf.append(c)
                i += 1
                while i < n:
                    if linha[i] == BACKSLASH and i + 1 < n:
                        buf.append(linha[i])
                        buf.append(linha[i + 1])
                        i += 2
                        continue
                    if linha[i] == QUOTE:
                        buf.append(linha[i])
                        i += 1
                        break
                    buf.append(linha[i])
                    i += 1
                continue
            if c == ",":
                campos.append("".join(buf))
                buf = []
                i += 1
                continue
            if c == ")":
                campos.append("".join(buf))
                buf = []
                i += 1
                break
            buf.append(c)
            i += 1
        yield campos


def _desaspas(bruto: str):
    """Converte um campo bruto (ainda com aspas/escapes) para str/None/mesmo-texto."""
    bruto = bruto.strip()
    if bruto == "NULL":
        return None
    if len(bruto) >= 2 and bruto.startswith(QUOTE) and bruto.endswith(QUOTE):
        interno = bruto[1:-1]
        interno = interno.replace(BACKSLASH + QUOTE, QUOTE).replace(BACKSLASH + BACKSLASH, BACKSLASH)
        return interno
    return bruto


class DumpFile:
    """Um dump mysqldump aberto e mantido em memoria (so o texto das linhas --
    o parsing de cada tabela ainda e feito sob demanda, em `ler_tabela`).

    Abrir isto UMA VEZ por script e chamar `.ler_tabela(...)` varias vezes e
    bem mais barato do que chamar a funcao solta `ler_tabela` varias vezes
    (que reabre e rele o arquivo do zero a cada chamada) -- importa quando o
    dump tem dezenas de MB, como o dump_sintetico.sql (~64 MB).
    """

    def __init__(self, caminho_sql: str):
        self.caminho_sql = caminho_sql
        with open(caminho_sql, encoding="utf-8", errors="replace") as f:
            self.linhas = f.readlines()

    def ler_tabela(self, nome_tabela: str, filtro=None) -> list[list]:
        """Le todas as linhas de `nome_tabela` (ja carregado em memoria).

        filtro: funcao opcional (lista_de_campos_bruta) -> bool, aplicada
        ANTES de tirar as aspas (mais rapido para filtrar por uma coluna
        numerica simples, ex. `lambda c: c[3] == "13"`). Use para tabelas
        grandes como tab_resultados, onde carregar as 121 mil linhas por
        completo nao e necessario.

        Retorna uma lista de linhas, cada uma uma lista de campos ja SEM
        aspas (str para texto, None para NULL, str tambem para numeros --
        quem chama converte para int/float conforme precisar).
        """
        inicio, fim = _encontra_bloco(self.linhas, nome_tabela)
        if inicio is None:
            raise ValueError(f"tabela nao encontrada no dump: {nome_tabela!r}")

        saida = []
        for i in range(inicio, fim):
            linha = self.linhas[i]
            if not linha.startswith("INSERT INTO"):
                continue
            for campos_brutos in _tuplas_da_linha(linha):
                if filtro is not None and not filtro(campos_brutos):
                    continue
                saida.append([_desaspas(c) for c in campos_brutos])
        return saida


def ler_tabela(caminho_sql: str, nome_tabela: str, filtro=None) -> list[list]:
    """Conveniencia para ler UMA tabela isolada (abre e fecha o dump na hora).
    Para ler varias tabelas do mesmo arquivo num script, use DumpFile
    diretamente e reuse a instancia -- ver docstring do modulo."""
    return DumpFile(caminho_sql).ler_tabela(nome_tabela, filtro=filtro)
