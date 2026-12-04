"""
monitor_core.py -- NUCLEO de verificacao das propriedades formais (phi1..phi6).

+============================================================================+
|  ATENCAO -- ESTE ARQUIVO SERA REESCRITO EM C NA FASE 2.                     |
|                                                                            |
|  Ele foi escrito de proposito num subconjunto "pobre" de Python:            |
|    - recebe apenas listas paralelas de numeros e inteiros                    |
|      (nada de dataclass, dict, string, None dentro da logica);              |
|    - cada propriedade e uma funcao pequena, sem estado e sem dependencias;   |
|    - o retorno e sempre uma tupla de 4 posicoes fixas (mapeavel a uma        |
|      struct em C preenchida por ponteiro).                                   |
|                                                                            |
|  Objetivo da Fase 2: rodar o ESBMC sobre a versao em C deste arquivo e      |
|  provar que o proprio monitor nao tem bug de implementacao (acesso fora de  |
|  limites de vetor, divisao por zero, overflow aritmetico), com um assert()  |
|  por propriedade.                                                            |
+============================================================================+

--------------------------------------------------------------------------------
ARQUITETURA (receita 13 "Recipe A" -- historico completo no README)
--------------------------------------------------------------------------------
NENHUM limiar numerico fica hardcoded aqui: os limiares MIN/MAX sao
parametros de RECEITA e DIFEREM por circuito (frontal x traseira, a mesma
maquina com cabecas de enchimento diferentes). Todos (phi1..phi5) chegam
como parametro, vindos de config.py / config_receita13.json (monitor
sintetico) ou de receita_sql.py, por revisao (validacao contra dado real).

phi1, phi3 e as janelas genericas janela_<FASE> tem A MESMA estrutura
logica -- "nesta fase, o valor medido tem de ficar numa janela
[minimo, maximo)" -- e por isso sao UMA UNICA funcao generica,
check_janela_na_fase(), chamada uma vez por fase ativa com MIN/MAX em
monitor.py. Ver o comentario dentro dela sobre por que G(...) e
F(fase)->... dao no mesmo aqui.

MUDANCA v6 (codigo do CLP do fabricante): P30 (teste de pressao) e P60 (teste de
vacuo) so tem TARGET na receita, mas o programa do CLP usa o TARGET como PERDA
MAXIMA tolerada (e o PV gravado e a perda). Ganharam a propria checagem,
check_perda_maxima() -- `perda_P30`/`perda_P60`, fronteira FECHADA. Ver a
funcao e o README ("O que o codigo do CLP esclareceu").

MUDANCA ADICIONAL (validacao contra dado real, banco dump_sintetico.sql): phi2
(Nivelamento) DEIXOU de usar check_janela_na_fase. O valor bruto de P100
(P100_PV) nunca e gravado por este equipamento em tab_resultados -- e uma
limitacao real de observabilidade, nao uma simplificacao nossa. phi2 agora e
check_falha_nao_reportada(): verifica se o proprio equipamento reportou o
codigo de falha de nivelamento para aquele ciclo (campo ID_FALHA), em vez de
recalcular a partir de um valor que nao existe. Ver a funcao para detalhes e
o README, secao "phi2 -- de janela de valor a verificacao estrutural".

--------------------------------------------------------------------------------
VOCABULARIO (para quem vem da mecanica, nao da logica temporal)
--------------------------------------------------------------------------------
  G phi   ("globally" / "sempre"):  phi tem de valer em TODOS os instantes do
          trace. E uma propriedade de SEGURANCA -- "nada de ruim acontece".
          Basta UM ponto violar para a propriedade inteira falhar.
          -> phi1, phi2, phi3, janela_<FASE>, perda_<FASE>, phi4.

  F phi   ("finally" / "eventualmente"):  phi tem de valer em ALGUM instante.
          E uma propriedade de VIVACIDADE -- "algo bom acaba acontecendo".
          -> phi5 (na forma limitada F<=T, abaixo).

  F<=T phi ("bounded eventually" / "eventualmente dentro de T"):  phi tem de
          valer em algum instante DENTRO de T unidades de tempo. E o que torna
          phi4 e phi5 verificaveis num trace finito.

--------------------------------------------------------------------------------
CONTRATO DE RETORNO -- toda funcao check_* devolve a tupla:
    (violado, indice_fase, valor_observado, limite)

    violado          : int  -- 0 = propriedade satisfeita/nao aplicavel,
                              1 = violada
    indice_fase      : int  -- indice (0..12) da fase onde a violacao (ou a
                              avaliacao) ocorreu; -1 se nao aplicavel; -2/-3
                              sao marcadores especiais de phi6 (ver adiante)
    valor_observado  : float -- o valor medido relevante
    limite           : float -- o limiar esperado (o mais proximo cruzado,
                               quando ha dois lados como em check_janela_na_fase)

Em C isto vira:
    typedef struct { int violado; int indice_fase;
                     double valor_observado; double limite; } CheckResult;
--------------------------------------------------------------------------------
"""

# Maior double finito (IEEE 754 binario64). `nao_finito` evita math.isfinite de proposito:
# o mesmo codigo vira C sem biblioteca (monitor_core.c), onde NaN e detectado por x != x.
DBL_MAX = 1.7976931348623157e308


def nao_finito(x):
    """True se x e NaN ou +-infinito. ENTRADA NAO FINITA = VIOLACAO (fail-safe).

    Uma leitura NaN ou infinita (sensor com defeito, campo corrompido, parse de
    texto) nao e um valor medido: aceita-la como "sem violacao" mascararia
    justamente o pior caso. Antes desta guarda, NaN passava por todas as
    comparacoes (`v < min` e `v >= max` sao ambas falsas para NaN) e era aceito.
    Vale para os DADOS (valores e timestamps); limites/parametros de receita sao
    configuracao confiavel, mas um limite nao finito tambem reprova (nao ha como
    avaliar contra ele)."""
    return x != x or x > DBL_MAX or x < -DBL_MAX


# Numero de fases conhecidas do automato (ver automaton.NUM_PHASES). Repetido
# aqui (nao importado) para manter este arquivo autocontido -- em C sera um
# #define NUM_PHASES 13.
NUM_PHASES = 13

# Indices das fases usadas pelas propriedades formais. Tem de bater com
# automaton.Phase.
IDX_STANDBY = 0
IDX_P20 = 2
IDX_P50 = 4    # phi3 -- Primeiro Vacuo (teste de vazamento embutido)
IDX_P80 = 7    # phi1 -- Carga
IDX_P100 = 10  # Nivelamento -- indice mantido por documentacao/generalidade;
               # phi2 NAO usa mais este indice (ver check_falha_nao_reportada)
               # porque P100_PV nunca e gravado pelo equipamento real.
IDX_PROCESS_END = 12

# Sentinela para "a fase nao registrou saida". None nao existe em C; la este
# campo do vetor de timestamps de saida sera um valor negativo (ex. -1.0).
TIMESTAMP_INEXISTENTE = -1.0


# ========================================================================= #
# phi1, phi3, janela_<FASE> -- G(estado = idx_fase -> minimo <= valor < maximo) #
# ========================================================================= #
def check_janela_na_fase(n, states, valor, idx_fase, minimo, maximo):
    """Checagem generica de janela numa fase especifica.

    Usada, em monitor.py, para phi1 (P80 - Carga), phi3 (P50 - Primeiro
    Vacuo) e para qualquer outra fase ativa com MIN/MAX definidos na receita
    (resultado `janela_<FASE>`, ex. janela_P20, janela_P90 na receita
    Recipe A) -- ver monitor.py e README, secao de generalizacao.

    Por que UMA funcao serve para todas essas, mesmo phi2 tendo sido
    formalizada originalmente como "F(estado=X) -> ..." (vivacidade) e as
    demais como "G(estado=X -> ...)" (seguranca): cada fase ocorre NO MAXIMO
    UMA VEZ por ciclo. Se a fase nao ocorre, as duas formas sao vacuamente
    verdadeiras; se ocorre, a unica coisa a checar e se o valor esta na
    janela. A diferenca entre G e F so importaria se a fase pudesse se
    repetir dentro do mesmo trace. (phi2 em si NAO usa mais esta funcao --
    foi redesenhada, ver check_falha_nao_reportada.)

    FRONTEIRAS -- ASSIMETRICAS, CONFIRMADO EMPIRICAMENTE (nao por simetria
    matematica "bonita"): validamos contra os ciclos reais da receita 13
    ("Recipe A", dump_sintetico.sql) cruzando cada falha catalogada em
    tab_falhas_processo com o valor (PV) efetivamente medido:
      - MAX: dentre 518 falhas reais de "VALOR MAXIMO ATINGIDO" avaliaveis,
        16 (3,1%) tem PV == MAX EXATAMENTE, e ZERO tem PV < MAX -- ou seja,
        quando o valor bate exato no maximo, e SEMPRE falha real segundo o
        proprio equipamento. Confirmamos tambem que NENHUM ciclo "sem falha"
        real le PV == MAX (zero risco de novo falso positivo). Por isso a
        fronteira MAX e ABERTA: valor < maximo satisfaz; valor >= maximo
        viola. ("valor maximo atingido" ocorre exatamente em valor == MAX --
        ver relatorio de validacao da receita 13.)
      - MIN: dentre 76 falhas reais de "VALOR MINIMO NAO ATINGIDO"
        avaliaveis, ZERO (0%) tem PV == MIN exatamente -- as 76 (100%) ja
        tem PV < MIN, ou seja, o equipamento so acusa "minimo nao atingido"
        quando o valor fica visivelmente ABAIXO do minimo, nunca exatamente
        nele. Isso NAO confirma a mesma logica de fronteira aberta para MIN
        -- a assimetria e intencional, baseada em evidencia, nao uma
        inconsistencia nossa. A fronteira MIN continua FECHADA: valor >=
        minimo satisfaz; valor < minimo viola (inalterado).

    Retorno: se violado, 'limite' e o limite MAIS PROXIMO que foi cruzado
    (minimo se o valor ficou abaixo, maximo se ficou no maximo ou acima) --
    facilita o relatorio. Se a fase nao ocorre no trace, devolve
    (0, -1, 0.0, maximo).
    """
    i = 0
    while i < n:
        if states[i] == idx_fase:
            v = valor[i]
            # NaN/infinito (no valor ou nos limites) e violacao: ver nao_finito().
            if nao_finito(v) or nao_finito(minimo) or nao_finito(maximo):
                return (1, i, v, minimo if v < 0.0 else maximo)
            if v < minimo:
                return (1, i, v, minimo)
            if v >= maximo:
                return (1, i, v, maximo)
            return (0, i, v, maximo)
        i = i + 1
    return (0, -1, 0.0, maximo)  # fase ausente -> vacuamente OK


# ========================================================================= #
# perda_<FASE> -- G(estado = idx_fase -> valor <= limite)   (P30, P60)        #
# ========================================================================= #
def check_perda_maxima(n, states, valor, idx_fase, limite):
    """Checagem de PERDA MAXIMA numa fase de teste de estanqueidade (P30 =
    teste de pressao, P60 = teste de vacuo).

    ORIGEM (codigo do CLP, nao deducao nossa): no programa do CLP do fabricante
    (projeto TIA "PROJ_CLP", FC2/FC18/FC20 "PASSO 030" e "PASSO 060") o
    limite destes dois passos e calculado em tempo de execucao a partir da
    leitura de INICIO do passo:
        P30:  TESTE_PRESSAO = TPR1 - DESEJADO      (perda de pressao)
        P60:  TESTE_VACUO   = TVC1 + DESEJADO      (perda de vacuo)
    e, ao fim do timer TEMPO, `FUNC_IN_RANGE` reprova se a leitura saiu
    desse limite (codigos de falha 30 e 61). Ou seja, `DESEJADO` -- o
    `TARGET` da receita -- e a PERDA MAXIMA TOLERADA, e o PV gravado em
    tab_resultados para P30/P60 e essa perda (delta), nao um valor
    absoluto. Antes de ler o codigo do CLP achavamos que P30/P60, por terem
    so TARGET na receita, "nao tinham janela formal".

    EVIDENCIA NO DADO REAL (receita 13, 18.996 ciclos): entre os ciclos
    "sem falha" 0 de 17.807 tem PV > TARGET em P30 ou P60 (maximo observado
    em P30 = TARGET); entre as falhas de codigo 61 (teste de vacuo), 69 de
    70 tem PV > TARGET. Aplicar esta regra reduz os falsos negativos de 47
    para 5 sem nenhum falso positivo novo.

    FRONTEIRA FECHADA no topo (`valor > limite` viola; `valor == limite`
    satisfaz) -- igual ao `FUNC_IN_RANGE` do CLP, e diferente do MAX das
    janelas (que e aberto): aqui nao ha o argumento de arredondamento, e os
    dados tem 1 ciclo "sem falha" com PV == TARGET em P30.

    Retorno igual ao de check_janela_na_fase: (violado, indice_fase,
    valor_observado, limite); fase ausente -> (0, -1, 0.0, limite).
    """
    i = 0
    while i < n:
        if states[i] == idx_fase:
            v = valor[i]
            # NaN/infinito (no valor ou no limite) e violacao: ver nao_finito().
            if nao_finito(v) or nao_finito(limite):
                return (1, i, v, limite)
            if v > limite:
                return (1, i, v, limite)
            return (0, i, v, limite)
        i = i + 1
    return (0, -1, 0.0, limite)  # fase ausente -> vacuamente OK


# ========================================================================= #
# phi2 -- G(ciclo -> ID_FALHA != codigo_falha_nivelamento)                    #
# ========================================================================= #
def check_falha_nao_reportada(id_falha_ciclo, codigo_falha_proibido):
    """phi2, REDESENHADA (ver monitor_core.py no topo do arquivo e o README,
    secao "phi2 -- de janela de valor a verificacao estrutural").

    Formalizacao ANTIGA -- F(estado=P100) -> MIN_100 <= valor <= MAX_100 --
    era baseada em ler o valor medido de P100 (Nivelamento). Descobrimos, ao
    validar contra o banco real (dump_sintetico.sql, tab_resultados), que o campo
    P100_PV NUNCA e gravado nessa tabela em nenhum dos 121.467 ciclos
    historicos -- o PLC tem a tag (tab_tags_plc: PLC_PC_P100_PV_1/2/3), mas o
    valor simplesmente nao chega a ser persistido pelo sistema de controle.
    Isso NAO e uma simplificacao nossa por conveniencia: e uma LIMITACAO REAL
    DE OBSERVABILIDADE do equipamento -- nao existe, hoje, valor bruto de
    nivelamento para comparar contra MIN/MAX.

    Formalizacao NOVA -- G(ciclo -> ID_FALHA != codigo_falha_nivelamento) --
    usa o que o proprio equipamento SABE reportar: o campo ID_FALHA de
    tab_resultados, que e preenchido pelo PLC quando ele mesmo detecta (com
    sua propria logica interna, que nao expomos) que o nivelamento falhou.
    Trocamos "recalcular a partir de um valor bruto" por "confiar no
    diagnostico que o equipamento ja faz", porque o primeiro e impossivel com
    o dado disponivel.

    Diferente de check_janela_na_fase, esta checagem NAO opera sobre um
    vetor de fases do trace -- e uma condicao sobre o CICLO inteiro (um fato
    relatado pelo equipamento, nao uma amostra de sensor numa fase especifica).
    Por isso nao ha "states"/"valor" aqui, e indice_fase no retorno e sempre -1.

    id_falha_ciclo        : int -- o codigo de falha que o equipamento
                                  reportou para este ciclo (campo ID_FALHA)
    codigo_falha_proibido : int -- o codigo que significa "falha de
                                  nivelamento" NESTE circuito (30 = frontal,
                                  70 = traseira -- ver tab_falhas_processo;
                                  o codigo "sem falha" e DIFERENTE por
                                  circuito: 0/40/80 para frontal/traseira/
                                  embreagem, entao NUNCA comparar contra 0
                                  direto)
    """
    if id_falha_ciclo == codigo_falha_proibido:
        return (1, -1, float(id_falha_ciclo), float(codigo_falha_proibido))
    return (0, -1, float(id_falha_ciclo), float(codigo_falha_proibido))


# ========================================================================= #
# phi4 -- G(entrar(fase_i)  ->  F<=T_i_max(sair(fase_i)))                     #
# ========================================================================= #
def check_phi4_duracao_fases(n, states, t_in, t_out, t_max_por_fase, num_estados=NUM_PHASES):
    """Seguranca com prazo: cada fase executada tem de SAIR dentro de
    T_i_max segundos apos ENTRAR. Duas formas de violar:
      (a) a fase saiu, mas demorou mais que o limite;
      (b) a fase nunca saiu (t_out == TIMESTAMP_INEXISTENTE) -- sintoma do
          "ciclo travado" (ex. falha de comunicacao no K-bus) que motivou
          o projeto. O prazo expirou sem a fase terminar.
    Para na primeira violacao.

    t_in           : list[float] -- timestamp de entrada de cada registro (s)
    t_out          : list[float] -- timestamp de saida; TIMESTAMP_INEXISTENTE
                                    se a fase nao terminou
    t_max_por_fase : list[float] -- vetor de `num_estados` posicoes; limite por
                                    indice de fase (0.0 para fases que nao
                                    deveriam ocorrer nesta receita)
    num_estados    : int         -- tamanho do espaco de estados (NUM_PHASES = 13 para
                                    as fases da receita; NUM_PASSOS = 22 para os
                                    passos do CLP no monitor online -- ver
                                    plc_model.py). Estado fora de [0, num_estados)
                                    e divergencia de modelo.

    valor_observado no retorno = duracao medida (s), ou TIMESTAMP_INEXISTENTE
    se a fase nao terminou.
    """
    i = 0
    while i < n:
        s = states[i]
        # Guarda de limites de vetor -- o ESBMC vai checar isto na Fase 2.
        # Uma fase fora de 0..NUM_PHASES-1 e ela propria uma divergencia de modelo.
        if s < 0 or s >= num_estados:
            return (1, i, 0.0, 0.0)
        limite = t_max_por_fase[s]
        # timestamp ou limite NaN/infinito: nao ha duracao valida -> violacao (ver nao_finito()).
        # (o sentinela TIMESTAMP_INEXISTENTE = -1.0 e finito e segue para o caso (b).)
        if nao_finito(t_in[i]) or nao_finito(t_out[i]) or nao_finito(limite):
            return (1, i, 0.0, limite)
        if t_out[i] == TIMESTAMP_INEXISTENTE:
            return (1, i, TIMESTAMP_INEXISTENTE, limite)  # caso (b)
        dur = t_out[i] - t_in[i]
        if dur > limite:
            return (1, i, dur, limite)  # caso (a)
        i = i + 1
    return (0, -1, 0.0, 0.0)


# ========================================================================= #
# phi5 -- G(entrar(P20)  ->  F<=T_ciclo_max(entrar(PROCESS_END)))             #
# ========================================================================= #
def check_phi5_duracao_ciclo(n, states, t_in, t_out, idx_fase_inicio, idx_fase_fim, t_ciclo_max):
    """Vivacidade com prazo, restrita ao trecho AUTOMATIZADO do ciclo.

    Decisao de projeto: o relogio de phi5 comeca em idx_fase_inicio = P20 (a
    primeira fase automatizada real da receita), NAO em STANDBY. STANDBY e
    espera indefinida por natureza -- a maquina fica parada aguardando o
    operador colocar a proxima peca -- e nao e uma propriedade de seguranca
    do PROCESSO em si; incluir seu tempo geraria falso positivo toda vez que
    o operador demorasse um pouco mais entre pecas. Pelo mesmo motivo, TRANSIT
    (deslocamento mecanico, tambem fora da receita) fica fora desta soma; sua
    duracao continua sendo reportada como METRICA informativa em monitor.py/
    main.py, mas nao participa desta propriedade formal.

    Duas formas de violar:
      (a) idx_fase_fim foi atingido, mas tarde demais;
      (b) idx_fase_fim nunca foi atingido apos idx_fase_inicio -- o processo
          automatizado nao fechou.
    Se idx_fase_inicio nunca ocorre no trace, a propriedade NAO E AVALIAVEL
    (devolve violado=0, indice_fase=-1 -- quem chama trata como N/A, distinto
    do caso (b) que devolve violado=1).

    valor_observado no retorno = tempo decorrido (s) de idx_fase_inicio ate
    idx_fase_fim (caso a) ou ate a ultima fase observada (caso b).
    """
    i = 0
    while i < n and states[i] != idx_fase_inicio:
        i = i + 1
    if i >= n:
        return (0, -1, 0.0, t_ciclo_max)  # fase inicial ausente -> nao avaliavel

    t_start = t_in[i]
    if nao_finito(t_start) or nao_finito(t_ciclo_max):
        return (1, i, 0.0, t_ciclo_max)  # relogio de inicio invalido -> violacao
    j = i
    while j < n and states[j] != idx_fase_fim:
        j = j + 1
    if j < n:
        if nao_finito(t_in[j]):
            return (1, j, 0.0, t_ciclo_max)
        dur = t_in[j] - t_start
        if dur > t_ciclo_max:
            return (1, j, dur, t_ciclo_max)  # caso (a)
        return (0, j, dur, t_ciclo_max)

    # caso (b): idx_fase_fim nunca ocorreu apos idx_fase_inicio.
    last = n - 1
    fim = t_out[last]
    if fim == TIMESTAMP_INEXISTENTE:
        fim = t_in[last]
    if nao_finito(fim):
        return (1, -1, 0.0, t_ciclo_max)
    return (1, -1, fim - t_start, t_ciclo_max)


# ========================================================================= #
# phi6 -- conformidade da sequencia ativa da receita                          #
# ========================================================================= #
def check_phi6_sequencia_ativa(n, states, active_sequence, num_active):
    """Verifica se o trace percorre EXATAMENTE a sequencia ativa da receita
    em vigor (derivada do campo ATIVO de cada fase, por revisao -- ver
    automaton.build_active_sequence; na Recipe A sao 10 fases, nao as 13
    conhecidas).

    Cobre dois tipos de divergencia modelo <-> planta:
      - o ciclo trava / pula fase / troca a ordem;
      - uma fase DESATIVADA nesta receita (na Recipe A: P70, P85, P106) aparece
        no trace -- por ex. uma reversao indevida de receita ou erro de
        rotulagem de fase no PLC. Como essas fases nao fazem parte de
        active_sequence, qualquer uma delas aparecendo ja produz uma
        divergencia de POSICAO (o codigo de fase visto na posicao i nao bate
        com o esperado ali), capturada pelo mesmo mecanismo abaixo.

    Marcadores de retorno em indice_fase:
      -2  -> trace CURTO: parou antes de completar a sequencia ativa (travou)
      -3  -> trace LONGO: tem mais fases que a sequencia ativa
      >=0 -> posicao onde a sequencia divergiu; valor_observado = fase vista,
             limite = fase esperada (ambos como float do indice 0..12)

    active_sequence : list[int] -- os indices de fase esperados, em ordem
    num_active      : int       -- len(active_sequence)
    """
    m = n if n < num_active else num_active
    i = 0
    while i < m:
        if states[i] != active_sequence[i]:
            return (1, i, float(states[i]), float(active_sequence[i]))
        i = i + 1

    if n < num_active:
        return (1, -2, float(n), float(num_active))  # trace curto
    if n > num_active:
        return (1, -3, float(n), float(num_active))  # trace longo
    return (0, -1, 0.0, 0.0)


# ========================================================================= #
# phi6 (v7) -- G(passo(i) -> passo(i+1) in ARESTAS)   (relacao de transicao)  #
# ========================================================================= #
def check_transicoes_validas(n, states, edge_from, edge_to, num_edges, inicial):
    """phi6 como RELACAO DE TRANSICAO: todo par de passos consecutivos
    (states[i-1], states[i]) tem de ser uma aresta valida do grafo do CLP, e,
    se `inicial >= 0`, o primeiro passo tem de ser `inicial`.

    Substitui, no monitor ONLINE, a comparacao com uma lista fixa de fases
    (check_phi6_sequencia_ativa): o CLP nao executa uma sequencia unica -- toda
    falha ou parada do operador DESVIA para P40 -> P100/P110, e esse aborto e um
    caminho LEGITIMO. O grafo (plc_model.py) aceita o fluxo nominal E os desvios,
    e rejeita o que o CLP nao faz: voltar de passo, pular passo de receita ativo,
    entrar em passo nunca ativado (105/106/132).

    states               : list[int] -- indices densos de passo (plc_model.IDX)
    edge_from, edge_to   : list[int] -- num_edges arestas validas (a -> b)
    inicial              : int       -- passo exigido em states[0]; -1 = nao exige

    Retorno (violado, indice, valor_observado, limite):
      par invalido em i (i >= 1):  (1, i, states[i], states[i-1])    -- destino, origem
      primeiro passo errado:       (1, 0, states[0], inicial)
      valido / trace vazio:        (0, -1, 0.0, 0.0)
    """
    if n > 0 and inicial >= 0 and states[0] != inicial:
        return (1, 0, float(states[0]), float(inicial))
    i = 1
    while i < n:
        a = states[i - 1]
        b = states[i]
        achou = 0
        k = 0
        while k < num_edges:
            if edge_from[k] == a and edge_to[k] == b:
                achou = 1
            k = k + 1
        if achou == 0:
            return (1, i, float(b), float(a))
        i = i + 1
    return (0, -1, 0.0, 0.0)
