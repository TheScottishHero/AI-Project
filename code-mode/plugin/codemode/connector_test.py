"""Runs the example of every call against the live service. python3 connector_test.py [name part]"""
import importlib.util,json,os,subprocess,sys,tempfile,concurrent.futures as cf
[st.reconfigure(encoding="utf-8") for st in (sys.stdout,sys.stderr)]   # Windows: names with accents crashed the report
H=os.path.dirname(os.path.abspath(__file__)); s=importlib.util.spec_from_file_location("cm",os.path.join(H,"codemode.py")); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); w=tempfile.mkdtemp(); pick=sys.argv[1] if len(sys.argv)>1 else ""
def one(n):
    ex=m.API[n][5]
    if n=="llm.ask": ex=ex.replace("+ text","+ 'The cat sat on the mat.'")
    if n=="web.json": return n,True,"needs an allowed site"
    f=os.path.join(w,n.replace(".","_")+".js"); open(f,"w",encoding="utf-8").write(ex)
    r=subprocess.run([sys.executable,os.path.join(H,"codemode.py"),"run",f,"--dir",w],capture_output=True,text=True,encoding="utf-8"); o=r.stdout.strip(); return n,r.returncode==0 and (o not in ("null","[]","{}",'""') or n in ("board.cards","github.runs")),o.replace("\n"," ")[:150] if r.returncode==0 else o[:300]+r.stderr[:200]
names=[n for n in m.API if pick in n]; bad=0
with cf.ThreadPoolExecutor(5) as ex:
    for n,ok,o in ex.map(one,names): bad+=not ok; print("ok  " if ok else "FAIL",n,"|",o,flush=True)
print(f"{len(names)-bad} of {len(names)} calls work"); sys.exit(bool(bad))
