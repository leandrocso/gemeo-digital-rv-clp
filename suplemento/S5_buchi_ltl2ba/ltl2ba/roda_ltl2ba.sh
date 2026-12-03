#!/bin/bash
# Baixa ltl2ba 1.3 por HTTP, confere o SHA-256 do nixpkgs e SO ENTAO compila e roda verifica_buchi.sh do kit (/kit).
set -euo pipefail
ESP=912877cb2929cddeadfd545a467135a2c61c507bbd5ae0edb695f8b5af7ce9af
T=/tmp/ltl2ba-1.3.tar.gz
URL=""
for u in http://www.lsv.fr/~gastin/ltl2ba/ltl2ba-1.3.tar.gz http://www.lsv.ens-cachan.fr/~gastin/ltl2ba/ltl2ba-1.3.tar.gz; do
  if python3 -c "import sys,urllib.request;urllib.request.urlretrieve(sys.argv[1],sys.argv[2])" "$u" "$T"; then URL=$u; break; fi
  echo "falhou: $u"
done
[ -n "$URL" ] || { echo "DOWNLOAD FALHOU"; exit 2; }
OBT=$(sha256sum "$T" | cut -d' ' -f1)
if [ "$OBT" = "$ESP" ]; then R=CONFERE; else R="NAO CONFERE"; fi
{ echo "arquivo: ltl2ba-1.3.tar.gz"; echo "origem: $URL"; echo "bytes: $(stat -c %s "$T")"; echo "obtido:   $OBT"; echo "esperado: $ESP  (nixpkgs pkgs/by-name/lt/ltl2ba/package.nix)"; echo "resultado: $R"; date -u; } | tee /kit/ltl2ba_tarball.sha256
[ "$R" = CONFERE ] || { echo "PARADO: hash nao confere"; exit 3; }
conda install -y -q -c conda-forge spot=2.16.3 >/dev/null
apt-get update -qq >/dev/null && apt-get install -y -qq build-essential >/dev/null
cd /tmp && tar xzf "$T" && cd ltl2ba-1.3 && make -s && install -m 755 ltl2ba /usr/local/bin/ltl2ba
echo "ltl2ba instalado: $(command -v ltl2ba)"
cd /kit && bash verifica_buchi.sh
