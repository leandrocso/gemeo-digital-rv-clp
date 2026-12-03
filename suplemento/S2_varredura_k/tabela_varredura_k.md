# Varredura do limite k (MAX_N / MAX_E) — Fase 5

ESBMC 8.5.0/Z3, execução de 11/11/2026 11:41, 3 provas em paralelo (os tempos incluem a disputa pelo processador), timeout 900 s e limite de memória 4 GB por prova. Cada prova é o harness da suíte com o traço limitado a **k** registros (`#define MAX_N k`, e `MAX_E` em φ10) e `--unwind` ajustado; os harnesses originais não foram alterados. **OK** = todas as propriedades passaram; **falha** = alguma falhou; **TO** = passou do timeout; **MO** = passou do limite de memória; **n/r** = não rodado porque um k menor já deu TO/MO. Fonte: `resultados/varredura_k.csv`.

Valores de k que coincidem com o da suíte: janela/perda/φ9 k = 8, φ10S k = 12, φ10 k = 6, φ8 (completude) k = 8, B4 k = 4.

## 1. Tempo e resultado por propriedade e k

| Propriedade | Classe | k | Tempo (s) | Resultado | Memória (MB) |
|---|---|---|---|---|---|
| φ8 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ8 | 2 | 15 | OK | 177 |
| φ8 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ8 | 3 | 24 | OK | 176 |
| φ8 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ8 | 4 | 82 | OK | 238 |
| φ8 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ8 | 6 | 97 | OK | 238 |
| φ8 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ8 | 8 | 130 | OK | 268 |
| φ9 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ9 | 2 | 15 | OK | 146 |
| φ9 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ9 | 3 | 16 | OK | 147 |
| φ9 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ9 | 4 | 17 | OK | 148 |
| φ9 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ9 | 6 | 18 | OK | 158 |
| φ9 (B4) (`harness_b4_traco.c`) | veredito B4 sobre φ9 | 8 | 23 | OK | 161 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 2 | 7 | OK | 129 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 4 | 16 | OK | 134 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 8 | 62 | OK | 144 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 12 | 144 | OK | 155 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 16 | 282 | OK | 174 |
| φ1/φ3/φ5/φ6 (`harness_janela.c`) | safety com guarda | 22 | 524 | OK | 192 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 2 | 3 | OK | 124 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 4 | 4 | OK | 127 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 8 | 8 | OK | 133 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 12 | 18 | OK | 139 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 16 | 25 | OK | 144 |
| φ2/φ4 (`harness_perda.c`) | safety com guarda | 22 | 64 | OK | 163 |
| φ8 (completude) (`harness_phi4_completude.c`) | resposta com prazo | 2 | 25 | OK | 201 |
| φ8 (completude) (`harness_phi4_completude.c`) | resposta com prazo | 4 | 237 | OK | 272 |
| φ8 (completude) (`harness_phi4_completude.c`) | resposta com prazo | 8 | 212 | OK | 368 |
| φ8 (completude) (`harness_phi4_completude.c`) | resposta com prazo | 12 | 318 | OK | 387 |
| φ8 (completude) (`harness_phi4_completude.c`) | resposta com prazo | 16 | > 900 | **TO** | 588 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 2 | 18 | OK | 145 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 4 | 23 | OK | 157 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 8 | 40 | OK | 167 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 12 | 60 | OK | 180 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 16 | 104 | OK | 195 |
| φ9 (`harness_phi5.c`) | resposta com prazo | 22 | 222 | OK | 235 |
| φ10S (`harness_phi6.c`) | sequência | 2 | 5 | OK | 178 |
| φ10S (`harness_phi6.c`) | sequência | 4 | 22 | OK | 232 |
| φ10S (`harness_phi6.c`) | sequência | 8 | 39 | OK | 275 |
| φ10S (`harness_phi6.c`) | sequência | 12 | 55 | OK | 352 |
| φ10S (`harness_phi6.c`) | sequência | 16 | 113 | OK | 397 |
| φ10S (`harness_phi6.c`) | sequência | 22 | 247 | OK | 546 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 2 | 11 | OK | 169 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 4 | 37 | OK | 196 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 6 | 67 | OK | 221 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 8 | 192 | OK | 280 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 12 | 297 | OK | 362 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 16 | 619 | OK | 525 |
| φ10 (MAX_N = MAX_E = k) (`harness_transicoes.c`) | safety com guarda | 22 | > 900 | **TO** | 715 |

![tempo e memória × k](varredura_k_tempo.png)

## 2. Detecção de mutantes em função de k

M1 (perda: `v > limite` vira `v >= limite`) e M3 (φ10 aceita a aresta inválida P30 → P20; só `MAX_N` varia, `MAX_E` = 6), de `docs/tabela_mutantes.md`.

| Mutante | k | Tempo (s) | Resultado | Propriedade que detectou |
|---|---|---|---|---|
| M1 | 1 | 2 | **morto** | perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola) (harness_perda.c:72) |
| M1 | 2 | 3 | **morto** | perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola) (harness_perda.c:72) |
| M1 | 4 | 4 | **morto** | perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola) (harness_perda.c:72) |
| M1 | 8 | 9 | **morto** | perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola) (harness_perda.c:72) |
| M1 | 16 | 43 | **morto** | perda: 'violado' implica perda REALMENTE > limite (v == limite NAO viola) (harness_perda.c:72) |
| M3 | 1 | 15 | **sobreviveu** | — |
| M3 | 2 | 22 | **morto** | transicoes: 'OK' implica TODO par consecutivo no grafo (harness_transicoes.c:78) |
| M3 | 4 | 42 | **morto** | transicoes: 'OK' implica TODO par consecutivo no grafo (harness_transicoes.c:78) |
| M3 | 8 | 103 | **morto** | transicoes: 'OK' implica TODO par consecutivo no grafo (harness_transicoes.c:78) |
| M3 | 12 | 141 | **morto** | transicoes: 'OK' implica TODO par consecutivo no grafo (harness_transicoes.c:78) |

## 3. O que a varredura mostra

- **O custo cresce com k, mas só uma prova esgota o limite.** Com 15 min de timeout, **φ8 (completude) é a primeira a estourar, em k = 16** (k = 12 levou 318 s), e **φ10 em k = 22** (k = 16 levou 619 s, rodada isolada). Todas as outras terminam em k = 22: janela 524 s, perda 64 s, φ9 222 s e φ10S 247 s. A memória de pico fica em **no máximo 715 MB** (limite de 4 GB), então **nenhuma prova chegou a MO**; o gargalo é o tempo.
- **Janela, perda, φ9 e φ10S cobrem o ciclo inteiro:** o ciclo real tem até 22 passos, e essas quatro provas valem para qualquer traço de até 22 registros. φ10 vale até 16 registros e φ8 (completude) até 12; acima disso o resultado é TO e não há prova por BMC dentro do limite.
- **O custo não é regular.** φ8 (completude) levou 237 s em k = 4 e 212 s em k = 8: o tempo do SMT depende da instância e não só do tamanho, e as provas rodaram 3 em paralelo (as de φ10 em k = 16 e 22 rodaram sozinhas, portanto não são comparáveis com as demais).
- **A detecção de defeitos também depende de k (seção 2).** O M1 (fronteira de perda) é pego já com k = 1, porque o defeito aparece num único registro. O **M3 (aresta inválida em φ10) sobrevive com k = 1**, porque um traço de um registro não tem par de passos, e passa a ser morto de k = 2 em diante. O bad prefix de cada condição fixa o k mínimo que a enxerga (um registro para janela e perda; dois para φ10), por isso k pequeno basta para *achar* o defeito, e k grande serve para *garantir* ausência de defeito em traços longos.

## 4. Ligação com a k-indução

O ESBMC, em BMC, prova "para todo traço de até k registros": é uma garantia limitada ao k. Na k-indução (`c/resultado_kinducao.txt`, ESBMC 8.5.0/Z3) todos os harnesses com limite fixo concluem com a *forward condition* em k = MAX_N + 1 (por exemplo k = 9 para janela e perda, k = 13 para φ10S, k = 7 para φ10); como o próprio arquivo registra, é prova por **esgotamento do desdobramento**, não por indução propriamente dita: o loop do harness tem limite e, depois dele, não há mais execução a desdobrar. Dos harnesses de φ8, a soundness concluiu em k = 25 (1.258 s) e a **completude não concluiu em 1.800 s**. A varredura explica por quê: é justamente a prova de φ8 (completude) que tem o índice simbólico e o maior espaço de estados (até 24), e é a primeira cujo custo ultrapassa o timeout em BMC (k = 16). Sem um limite de tamanho no harness, o BMC não tem onde parar e a indução precisaria de um invariante, que o harness de φ8 não fornece. É o mesmo tipo de limite do caso `buflim` do artigo de Morse et al.: o custo cresce com o tamanho do traço até esgotar um recurso; aqui o recurso que esgota é o **tempo**, não a memória (MO no artigo). Esta fase não reexecutou a k-indução.

**Limites desta varredura:** (i) foi uma prova por classe, não toda a suíte; (ii) φ8 em soundness (29 min em k = 8 no original) ficou fora; (iii) os tempos dependem de 3 provas simultâneas; (iv) k é o limite de *registros do traço*, e a suíte prova a propriedade de cada função para qualquer traço desse tamanho, não do monitor inteiro rodando por vários ciclos.


## Como repetir

```bash
python varredura_k.py --esbmc <caminho do esbmc.exe> --workers 3 --timeout 900 --mem-gb 4
python varredura_k.py --so-doc   # só regenera a tabela e o gráfico a partir do CSV
```
