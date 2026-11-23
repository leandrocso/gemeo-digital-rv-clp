#!/bin/bash
# Compila o harness de conformidade (copia de main.c + rand_driver.inc) sobre uma COPIA do pacote do fabricante e roda os scripts, sem rede.
# Montagens: /pkg (pacote plc_pc25a01_sim, ro), /conf (esta pasta, ro; scripts em /conf/scripts), /out (logs, rw)
# Variaveis: W = numero de trabalhadores, K = indice deste (0..W-1): roda so os scripts de numero i com i % W == K
set -u
W=${W:-1}; K=${K:-0}
rm -rf /tmp/sim && mkdir -p /tmp/sim && cp -r /pkg/sim /tmp/sim/ && cd /tmp/sim/sim || exit 1
cp /conf/rand_driver.inc . || exit 1
cp /conf/main_conf.c . || exit 1
gcc -O2 -std=gnu11 -Wall -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unused-label -Wno-unused-function -c main_conf.c plc_rt.c blocks.c io_table.c db_layout.c 2>&1 | grep -v "^$" | head -20
gcc -o plcconf main_conf.o plc_rt.o blocks.o io_table.o db_layout.o -lm || exit 1
n=0; i=0
for s in /conf/scripts/${PAT:-conf}_*.txt; do
  i=$((i+1))
  [ $((i % W)) -eq $K ] || continue
  b=$(basename "$s" .txt)
  timeout 1500 ./plcconf "$s" 2>&1 | grep "^CF," > "/out/$b.csv"
  n=$((n+1))
done
echo "conformidade: worker $K/$W: $n scripts rodados"
