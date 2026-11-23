#!/bin/bash
# testa cada solver do ESBMC 8.5.0 (Linux) com um programa minimo
cd /t
for s in z3 bitwuzla boolector cvc5 cvc4 yices mathsat; do
  printf "%-10s " "$s"
  timeout 60 /esbmc/bin/esbmc t.c --"$s" --unwind 2 2>&1 | grep -E "VERIFICATION|not been built|ERROR|unrecognized" | head -2 | tr "\n" " "
  echo
done
echo "--- padrao (sem flag):"
/esbmc/bin/esbmc t.c --unwind 2 2>&1 | grep -E "Solving with solver" | head -2
