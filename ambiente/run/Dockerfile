FROM ubuntu:24.04
# so o necessario para os runners Python do projeto (rodar_liveness.py, mutantes/rodar_mutantes.py, varredura_k.py)
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-psutil \
 && rm -rf /var/lib/apt/lists/*
