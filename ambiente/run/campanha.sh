#!/bin/bash
# campanha.sh <solver> -- roda as suites do ESBMC 8.5.0 (Linux) com UM solver, dentro do contêiner Ubuntu.
#   solver: z3 | bitwuzla | boolector | cvc5
# Montagens esperadas: /esbmc (release do ESBMC, ro), /work (projeto, ro), /out (resultados, rw)
# Ordem: as rapidas primeiro (guarda, Fase 4, B4), depois a suite v19 sem o passo 4a (29 min no Z3/Windows; passa do limite de 15 min).
S="$1"
[ -n "$S" ] || { echo "uso: campanha.sh <solver>"; exit 1; }
OUT="/out/$S"
mkdir -p "$OUT"

# wrapper: acrescenta --<solver> a toda chamada do ESBMC feita pelos rodar_*.sh
cat > /tmp/esbmc_wrap.sh <<EOF
#!/bin/bash
exec /esbmc/bin/esbmc "\$@" --$S
EOF
chmod +x /tmp/esbmc_wrap.sh
export ESBMC=/tmp/esbmc_wrap.sh
export TIMEOUT=900

{
  /esbmc/bin/esbmc --version
  echo "solver: --$S"
  echo "inicio: $(date '+%F %T')"
  echo "threads visiveis: $(nproc)"
  echo "opcoes de cada prova: as dos rodar_*.sh (--unwind N --overflow-check [--nan-check] --multi-property) + --$S"
} > "$OUT/00_ambiente.txt"

cd /work/c
passo() {  # passo <arquivo-de-saida> <comando...>
  local f="$1"; shift
  local t0=$(date +%s)
  echo "[$(date +%T)] $f ..." >> "$OUT/progresso.txt"
  "$@" > "$OUT/$f" 2>&1
  echo "[$(date +%T)] $f: rc=$? em $(( $(date +%s) - t0 )) s" >> "$OUT/progresso.txt"
}

passo 04_guarda.txt     bash rodar_guarda.sh
passo 05_fase4.txt      bash rodar_fase4.sh
passo 03_b4.txt         bash rodar_b4.sh
export SO_PASSOS="1 2 2b 3 4b 5 6 7 8"
passo 02_suite_v19.txt bash rodar_verificacao.sh
echo "fim: $(date '+%F %T')" >> "$OUT/00_ambiente.txt"
echo "CAMPANHA CONCLUIDA ($S)" >> "$OUT/progresso.txt"
