#!/bin/bash
# compila e roda os cenarios da simulacao em C do CLP (pacote plc_pc25a01_sim) numa COPIA, dentro do contêiner (sem rede)
# montagens: /pkg (copia do pacote, ro), /out (saidas, rw)
set -u
rm -rf /tmp/sim && mkdir -p /tmp/sim && cp -r /pkg/sim /tmp/sim/ && cd /tmp/sim/sim || exit 1
{ gcc --version | head -1; echo "make:"; } > /out/00_compilacao.txt
make 2>&1 | tail -15 >> /out/00_compilacao.txt
echo "make rc=$?" >> /out/00_compilacao.txt
ls -la plcsim >> /out/00_compilacao.txt 2>&1
for c in 00_inicializa 01_ciclo_auto_A0 02_emergencia; do
  s=$(date +%s.%N)
  timeout 300 ./plcsim cenarios/$c.txt > /out/cenario_$c.txt 2>&1
  echo "$c rc=$? em $(echo "$(date +%s.%N) - $s" | bc 2>/dev/null || echo ?) s; $(wc -l < /out/cenario_$c.txt) linhas" >> /out/00_compilacao.txt
done
cat /out/00_compilacao.txt
