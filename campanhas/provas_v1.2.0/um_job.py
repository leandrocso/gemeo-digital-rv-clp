"""um_job.py -- roda UM job ESBMC dentro do conteiner (reforco b). Montagens: /esbmc (ro), /work (pasta c/, ro), /out (rw).
Uso: python3 um_job.py <id> <solver> <timeout_s> <esperado OK|FALHA> -- <args do esbmc sem o executavel nem o solver>
Grava /out/logs/<id>__<solver>.txt e acrescenta uma linha em /out/resultados.csv."""
import os, shutil, subprocess, sys, time
try:
    import psutil
except ImportError:
    psutil = None
jid, solver, tmo, esperado = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
args = sys.argv[sys.argv.index("--") + 1:]
shutil.copytree("/work", "/tmp/c", dirs_exist_ok=True)
os.makedirs("/out/logs", exist_ok=True)
cmd = ["/esbmc/bin/esbmc"] + args + [f"--{solver}"]
log = f"/out/logs/{jid}__{solver}.txt"
t0 = time.time(); pico = 0
with open(log, "w") as f:
    f.write("# " + " ".join(cmd) + "\n"); f.flush()
    pr = subprocess.Popen(cmd, cwd="/tmp/c", stdout=f, stderr=subprocess.STDOUT)
    to = False
    while pr.poll() is None:
        if psutil:
            try: pico = max(pico, psutil.Process(pr.pid).memory_info().rss // 2**20)
            except Exception: pass
        if time.time() - t0 > tmo:
            pr.kill(); to = True; break
        time.sleep(0.25)
    pr.wait()
dt = time.time() - t0
txt = open(log, errors="replace").read()
if to: ver = "TO"
elif pr.returncode in (-9, 137): ver = "MO"
elif "VERIFICATION SUCCESSFUL" in txt: ver = "OK"
elif "VERIFICATION FAILED" in txt: ver = "FALHA"
else: ver = f"sem veredito (rc={pr.returncode})"
npr = txt.count("Generated") and txt.split("Generated")[1].split("VCC")[0].strip() if "Generated" in txt else ""
confere = "sim" if ver == esperado else ("inconclusivo" if ver in ("TO", "MO") or ver.startswith("sem") else "NAO")
linha = f"{jid};{solver};{ver};{esperado};{confere};{dt:.0f};{pico};{' '.join(args)}\n"
with open("/out/resultados.csv", "a") as f: f.write(linha)
print(linha, end="")
