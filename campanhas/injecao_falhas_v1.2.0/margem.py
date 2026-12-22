# -*- coding: utf-8 -*-
"""E2 do plano (22/12/2026): sensibilidade da margem de phi8 e phi8min (10%, 20%, 30%), offline, nos logs ja gravados.
So muda plc_model.MARGEM_PHI4 e o valor-padrao de vetor_t_max; o resto e analisa_e2_phi8min.py sem alteracao."""
import re, sys, os
AQUI = os.path.dirname(os.path.abspath(__file__))
m = float(sys.argv.pop(1)); src = os.path.join(AQUI, "analisa_e2_phi8min.py")
code = open(src, encoding="utf-8").read().replace("v25.R25 = os.path.dirname(os.path.abspath(__file__))", "v25.R25 = AQUI")
code = code.replace("v25.main()", """
plc.MARGEM_PHI4 = MARGEM
_d = list(plc.vetor_t_max.__defaults__); _d[0] = MARGEM; plc.vetor_t_max.__defaults__ = tuple(_d)
v25.main()""")
exec(compile(code, src, "exec"), dict(__name__="x", __file__=src, AQUI=AQUI, MARGEM=m))
