"""E5 (22/12/2026): differential check of phi8min, Python rule x C function (phi8min.c, the one proved in ESBMC), offline.
(a) every step change of the original and the 50 mutants on the six scripts; (b) 200,000 random records, boundary values included."""
import ctypes as ct, glob, os, random, subprocess, sys, tempfile, importlib.util
sys.dont_write_bytecode=True
R25, C = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
spec=importlib.util.spec_from_file_location("v25",os.path.join(R25,"ferramentas","analisa_injecao_v25.py")); v25=importlib.util.module_from_spec(spec); spec.loader.exec_module(v25)
plc=v25.plc
SAI=set(plc.TIMER_FIXO_S)|{72,20,30,60}
so=os.path.join(tempfile.mkdtemp(),"p.so")
subprocess.check_call(["gcc","-O2","-shared","-fPIC","-o",so,os.path.join(C,"phi8min.c"),os.path.join(C,"monitor_core.c"),"-I",C])
class R(ct.Structure): _fields_=[("v",ct.c_int),("i",ct.c_int),("x",ct.c_double),("l",ct.c_double)]
f=ct.CDLL(so).check_phi8min_duracao; f.restype=R
def cc(st,ti,to,tm,ap):
    n=len(st); return f(n,(ct.c_int*n)(*st),(ct.c_double*n)(*ti),(ct.c_double*n)(*to),(ct.c_double*len(tm))(*tm),(ct.c_int*n)(*ap),len(tm))
def py(st,ti,to,tm,ap):       # rule of analisa_e2_phi8min.py: first record that applies, has left, and lasted less than the bound
    for i,s in enumerate(st):
        if not 0<=s<len(tm): return 1,i,0.0,0.0
        if ap[i] and to[i]!=-1.0 and to[i]-ti[i]<tm[s]: return 1,i,to[i]-ti[i],tm[s]
    return 0,-1,0.0,0.0
v25.CFG.update(p40="condicional",min_vis=1.0)
tot=viol=dif=tr_n=0
for d in sorted(glob.glob(os.path.join(v25.RIN,"logs","*"))):
    for s in v25.SCRIPTS:
        a=os.path.join(d,s+".csv"); o=os.path.join(v25.RIN,"logs","ORIG",s+".csv")
        if not os.path.isfile(a) or os.path.basename(d).startswith("_"): continue
        par=v25.ai.params(v25.ai.le(o)[0],"rodada"); tr=v25.filtra_inativos(v25.ai.le(a)[1],par,1.0)
        tm=[0.0]*plc.NUM_PASSOS
        for p in plc.PASSOS:
            te=plc.tempo_esperado_s(p,par)
            if te is not None: tm[plc.IDX[p]]=te/plc.MARGEM_PHI4-plc.ATRASO_PUBLICACAO_S
        st,ti,to,ap=[],[],[],[]
        for j in range(1,len(tr)):
            t,de,para,fl=tr[j]; te=plc.tempo_esperado_s(de,par)
            at=de not in plc.PASSOS_DE_RECEITA or par.get(f"P{de}",{}).get("ativo",1)==1
            st.append(plc.IDX[de]);ti.append(tr[j-1][0]);to.append(t)
            ap.append(int(te is not None and at and not(de==40 and tr[j-1][3]!=0) and de in SAI and plc.eh_nominal(de,para) and fl==0))
        tr_n+=1
        for k in range(len(st)):
            x=py(st[k:k+1],ti[k:k+1],to[k:k+1],tm,ap[k:k+1]); y=cc(st[k:k+1],ti[k:k+1],to[k:k+1],tm,ap[k:k+1])
            tot+=1; viol+=x[0]; dif+=x!=(y.v,y.i,y.x,y.l)
        x=py(st,ti,to,tm,ap); y=cc(st,ti,to,tm,ap); dif+=x!=(y.v,y.i,y.x,y.l)
print("logs:",tr_n,"traces,",tot,"records,",viol,"violations, disagreements",dif)
random.seed(20261222); dif=viol=0; N=20000
for _ in range(N):
    n=random.randint(1,14); tm=[random.choice([0.0,random.uniform(0,60)]) for _ in range(22)]
    st=[random.randint(-1,22) if random.random()<.03 else random.randrange(22) for _ in range(n)]
    ti=[round(random.uniform(0,900),2) for _ in range(n)]
    to=[-1.0 if random.random()<.1 else a+(tm[s] if 0<=s<22 and random.random()<.3 else random.uniform(0,90)) for a,s in zip(ti,st)]
    ap=[random.randint(0,1) for _ in range(n)]
    x=py(st,ti,to,tm,ap); y=cc(st,ti,to,tm,ap); viol+=x[0]; dif+=x!=(y.v,y.i,y.x,y.l)
print("random:",N,"traces,",viol,"violations, disagreements",dif)
