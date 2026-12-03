#!/bin/bash
# Passos que verifica_buchi.sh nao completou (a linha "autfilt --equivalent-to=<formula>" le a formula como arquivo e para o script).
# Mesmas provas, com a formula traduzida antes para automato. Nao edita nenhum script do kit.
set -uo pipefail
cd /kit
conda install -y -q -c conda-forge spot=2.16.3 >/dev/null
NEG='F(ini & G(!fim & !alm))'; PHI='G(ini -> F(fim | alm))'
O=saida/complemento_ltl2ba.txt; : > $O
eq() { n=$(autfilt "$1" --equivalent-to="$2" -c); echo "$3 : $([ "$n" = 1 ] && echo EQUIVALENTE || echo DIFERENTE)" | tee -a $O; }
{ echo "$(ltl2tgba --version | head -1)"; date -u; } | tee -a $O
ltl2tgba -B -H -f "$NEG" > /tmp/neg.hoa
ltl2tgba -B -H -f "$PHI" > /tmp/phi.hoa
eq saida/ltl2ba.hoa /tmp/neg.hoa "ltl2ba == L($NEG)"
eq manual.hoa /tmp/neg.hoa "manual == L($NEG)"
eq saida/ltl2ba.hoa programa_v32/monitor/buchi_spot/negphi_spot.hoa "ltl2ba == negphi_spot.hoa (Spot, v32)"
n=$(autfilt saida/ltl2ba.hoa --intersect=/tmp/phi.hoa --is-empty -c)
echo "L(ltl2ba) x L($PHI) vazio : $([ "$n" = 1 ] && echo SIM || echo NAO)" | tee -a $O
autfilt --stats='spot: %s estados, %e arestas, aceitacao %a' saida/spot.hoa | tee -a $O
autfilt --stats='ltl2ba: %s estados, %e arestas, aceitacao %a' saida/ltl2ba.hoa | tee -a $O
python3 -X utf8 confere_tabelas.py | tee saida/tabelas.txt
