#!/bin/bash
# campanha_py.sh <solver> -- liveness, mutantes e varredura de k (runners Python) com UM solver, no ESBMC 8.5.0 Linux.
# Espera a campanha das suites (campanha.sh) do MESMO solver terminar, para os tempos nao disputarem a CPU.
# Montagens: /esbmc (ro), /work (projeto, ro), /out (resultados, rw). O projeto e COPIADO para /tmp/proj (os runners gravam la).
S="$1"
[ -n "$S" ] || { echo "uso: campanha_py.sh <solver>"; exit 1; }
OUT="/out/$S/py"
mkdir -p "$OUT"
while ! grep -q "CAMPANHA CONCLUIDA" "/out/$S/progresso.txt" 2>/dev/null; do sleep 20; done

cat > /tmp/esbmc_wrap.sh <<EOF
#!/bin/bash
exec /esbmc/bin/esbmc "\$@" --$S
EOF
chmod +x /tmp/esbmc_wrap.sh

rm -rf /tmp/proj
cp -r /work /tmp/proj
cd /tmp/proj
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
W=/tmp/esbmc_wrap.sh
{ /esbmc/bin/esbmc --version; echo "solver: --$S"; echo "python: $(python3 --version)"; echo "inicio py: $(date '+%F %T')"; } > "$OUT/00_ambiente_py.txt"

passo() {  # passo <arquivo-de-saida> <comando...>
  local f="$1"; shift
  local t0=$(date +%s)
  echo "[$(date +%T)] $f ..." >> "$OUT/progresso.txt"
  "$@" > "$OUT/$f" 2>&1
  echo "[$(date +%T)] $f: rc=$? em $(( $(date +%s) - t0 )) s" >> "$OUT/progresso.txt"
}

passo 06_liveness.txt python3 rodar_liveness.py --esbmc $W --workers 3 --timeout 900
cp -f resultados/liveness_clp.csv "$OUT/liveness_clp.csv" 2>/dev/null
passo 07_mutantes.txt python3 mutantes/rodar_mutantes.py --esbmc $W --workers 3 --timeout 900 --saida "$OUT/mutantes.json"
passo 08_mutantes_fase4.txt python3 mutantes/rodar_mutantes.py --esbmc $W --workers 3 --timeout 900 --novas --saida "$OUT/mutantes_fase4.json"
passo 09_varredura_k.txt python3 varredura_k.py --esbmc $W --workers 3 --timeout 900 --mem-gb 4
cp -f resultados/varredura_k.csv "$OUT/varredura_k.csv" 2>/dev/null
echo "fim py: $(date '+%F %T')" >> "$OUT/00_ambiente_py.txt"
echo "CAMPANHA PY CONCLUIDA ($S)" >> "$OUT/progresso.txt"
