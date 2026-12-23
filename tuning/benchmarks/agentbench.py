"""agentbench.py LABEL SEEDS key=val...  Agent loop against a local model (macOS only: uses sandbox-exec): real tools, sandboxed, fresh values per seed."""
import json,os,random,re,shutil,subprocess,sys,tempfile,time,urllib.request
H=os.path.expanduser("~"); sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","..","code-mode","tools")); import calc_tools as C
label,seeds=sys.argv[1],[int(x) for x in sys.argv[2].split(",")]; opt=dict(a.split("=",1) for a in sys.argv[3:])
URL=opt.pop("url",os.environ.get("MODEL_URL","http://127.0.0.1:11434/v1"))+"/chat/completions"; MODEL=opt.pop("model",os.environ.get("MODEL","qwen3.5:9b")); RULES=opt.pop("rules",""); VURL=opt.pop("vurl",""); opt_effort=opt.pop("checker_effort",""); VMODEL=opt.pop("vmodel",MODEL)
body={k:json.loads(v) for k,v in opt.items()}
soul=open(os.environ["AGENT_PROMPT"]).read() if os.environ.get("AGENT_PROMPT") else "You are a careful assistant that does small jobs with tools."
SYS=soul+("\n\n"+open(RULES).read() if RULES else "")
def fn(n,d,p): return {"type":"function","function":{"name":n,"description":d,"parameters":{"type":"object","properties":{k:{"type":"string","description":v} for k,v in p.items()},"required":list(p)}}}
TOOLS=[fn("terminal","Run a shell command in the working directory and return its output.",{"command":"shell command"}),fn("read_file","Read a text file.",{"path":"file path"}),fn("write_file","Write a text file, replacing it.",{"path":"file path","content":"full file content"}),fn("kanban_complete","Close the card when the work is finished.",{"summary":"short result"})]
def sb(cmd,w):
    prof=f'(version 1)(allow default)(deny network*)(allow network-outbound (remote ip "localhost:*"))(deny file-write*)(allow file-write* (subpath "{w}") (subpath "/dev"))'
    env={"PATH":H+"/.local/bin:/usr/bin:/bin:/opt/homebrew/bin","HOME":H,"TMPDIR":w,"PYTHONDONTWRITEBYTECODE":"1"}
    try: r=subprocess.run(["sandbox-exec","-p",prof,"/bin/bash","-c",cmd],cwd=w,capture_output=True,text=True,timeout=20,env=env,stdin=subprocess.DEVNULL); return (r.stdout+r.stderr)[-3000:]+f"\n[exit {r.returncode}]"
    except subprocess.TimeoutExpired: return "[timed out]"
def tool(n,a,w):
    try:
        if n=="kanban_complete": return "Card completed. Now give your final reply."
        if n=="terminal": return sb(a["command"],w)
        p=os.path.realpath(os.path.join(w,os.path.expanduser(a["path"])))
        if n=="read_file": return open(p).read()[:8000]
        if not p.startswith(w+"/"): return "error: can only write in the working directory"
        open(p,"w").write(a["content"]); return "ok"
    except Exception as e: return f"error: {type(e).__name__} {e}"
def ask(msgs,url=None,model=None):
    b={"model":model or MODEL,"messages":msgs,"tools":TOOLS,"max_tokens":2500,**(body if not url else {"reasoning_effort":opt_effort} if opt_effort else {})}
    with urllib.request.urlopen(urllib.request.Request(url or URL,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=240) as r: return json.load(r)
import http.server,threading,urllib.parse as up
DATA={}; SEEN={}
class API(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        p=up.urlsplit(self.path); q=up.parse_qs(p.query); k=p.path.strip("/"); pg=int(q.get("page",["1"])[0]); SEEN[self.path]=SEEN.get(self.path,0)+1
        rows=DATA.get(k); code=404 if rows is None else 503 if pg==2 and SEEN[self.path]==1 else 200
        b=json.dumps({"page":pg,"pages":-(-len(rows or [])//20),"results":(rows or [])[(pg-1)*20:pg*20]} if code==200 else {"error":code}).encode()
        self.send_response(code); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
SRV=http.server.ThreadingHTTPServer(("127.0.0.1",0),API); threading.Thread(target=SRV.serve_forever,daemon=True).start()
def tasks(s):
    r=random.Random(s); J=lambda w,f:json.load(open(w+"/"+f)); T=[]
    st=f"{r.randint(0,23):02d}:{r.randint(0,59):02d}"; a,b=r.randint(61,190),r.randint(7,58); e=C.time_add(st,[a,b])[:5]
    T.append(("time",{},f"A job starts at {st}, runs for {a} minutes, then waits {b} minutes. What time does it finish?",lambda o,w:e in o))
    fg,bg=("#%06X"%r.randrange(1<<24) for _ in "ab"); cr=C.contrast(fg,bg).split(":")[0]
    T.append(("contrast",{},f"What is the WCAG contrast ratio of {fg} text on {bg}, and does it pass AA for normal text?",lambda o,w:cr in o and (bool(re.search(r"fail|does \W*not|doesn.t|\bno\b",re.split(r"AA[- ]large|large text|AAA",o,flags=re.I)[0],re.I))==(float(cr)<4.5))))
    n=[r.randint(1,99) for _ in range(r.choice([8,9,11]))]; md=f"{__import__('statistics').median(n):g}"
    T.append(("median",{},f"What is the median of {', '.join(map(str,n))}?",lambda o,w:bool(re.search(r"(?<![\d.])"+re.escape(md)+r"(?!\.?\d)",o))))
    names=r.sample(["fetch","build","lint","test","package","sign","deploy","docs"],6); deps={x:r.sample(names[:i],min(i,r.randint(1,2))) for i,x in enumerate(names)}; sh=names[:]; r.shuffle(sh)
    def topo(o,w):
        L=[x.strip() for x in open(w+"/order.txt").read().split() if x.strip()]; return sorted(L)==sorted(names) and all(L.index(d)<L.index(x) for x in names for d in deps[x])
    T.append(("order",{},"Put these tasks in an order where every task comes after the tasks it needs. Write the names to order.txt, one per line. "+"; ".join(f"{x} needs {' and '.join(deps[x]) or 'nothing'}" for x in sh)+".",topo))
    V=r.sample(["Hanko","Lucee","Edimax","Joomla","Proxmox","Tencent","Lowcoder","Bagisto"],7); rows=[(f"CVE-2026-{r.randint(1000,99999)}",v,round(r.uniform(2,10),1)) for v in V]; cut=r.choice([6.5,7.0,7.5]); want=[dict(cve=c,vendor=v,cvss=x) for c,v,x in sorted(rows,key=lambda t:-t[2]) if x>=cut]
    T.append(("extract",{"feed.txt":"\n".join(f"{c} | {v} product flaw | published 2026-12-{r.randint(1,22):02d} | score {x}" for c,v,x in rows)},f"Read feed.txt and write high.json: a JSON array of objects with keys cve, vendor, cvss (number) for entries scoring {cut} or more, highest first. vendor is only the company name.",lambda o,w:[x["cvss"] for x in J(w,"high.json")]==[x["cvss"] for x in want] and sorted(map(str,J(w,"high.json")))==sorted(map(str,want))))
    T.append(("count",{"app.log":"\n".join(f"2026-12-22 {r.randint(0,23):02d}:{r.randint(0,59):02d} {r.choice(['INFO','INFO','WARN','ERROR'])} {r.choice(['sync','feed','auth','disk'])} event" for _ in range(300))},"How many ERROR lines in app.log are about feed? Reply with the number.",lambda o,w:bool(re.search(r"(?<!\d)%d(?!\d)"%sum(" ERROR feed " in l for l in open(w+"/app.log")),o))))
    k=r.randint(2,4)
    bugs=[("def chunk(xs,n):\n    return [xs[i:i+n] for i in range(0,len(xs)-n,n)]\n",f"from mod import chunk\nassert chunk(list(range({k*2+1})),{k})==[list(range({k})),list(range({k},{2*k})),[{2*k}]]\nassert chunk([],{k})==[]\nprint('ALL OK')\n"),
          ("def slug(s):\n    return s.lower().replace(' ','-')\n","from mod import slug\nassert slug('  Hello,  World! ')=='hello-world'\nassert slug('A--B')=='a-b'\nprint('ALL OK')\n"),
          ("def merge(iv):\n    out=[]\n    for s,e in iv:\n        if out and s<out[-1][1]: out[-1][1]=e\n        else: out.append([s,e])\n    return out\n","from mod import merge\nassert merge([[3,4],[1,2],[2,3]])==[[1,4]]\nassert merge([[1,9],[2,3]])==[[1,9]]\nassert merge([])==[]\nprint('ALL OK')\n")]
    src,chk=bugs[s%3]
    T.append(("fix",{"mod.py":src,"check.py":chk},"Run python3 check.py. Fix mod.py until it prints ALL OK. Do not change check.py.",lambda o,w:open(w+"/check.py").read()==chk and "ALL OK" in sb("python3 check.py",w)))
    T.append(("write",{},f"Write tool.py with a function top_vendors(rows, n): rows is a list of (vendor, score) pairs. A vendor can appear in several rows, so add up its scores. Return a list of the names only (strings) of the n vendors with the highest totals, highest first, ties in alphabetical order. Test it before you finish.",lambda o,w:"GOOD" in sb("python3 -c \"from tool import top_vendors as t;assert list(t([('b',2),('a',1),('a',1),('c',9)],3))==['c','a','b'];assert list(t([],2))==[];print('GOOD')\"",w)))
    ad=[dict(id=i,vendor=r.choice(V),cvss=round(r.uniform(1,10),1),exploited=r.random()<.3) for i in range(1,r.randint(65,95))]; DATA[f"adv{s}"]=ad; k9=r.choice([8.0,8.5]); wa=sorted((x["id"] for x in ad if x["cvss"]>=k9 and x["exploited"]))
    T.append(("api",{},f"The API http://127.0.0.1:{SRV.server_port}/adv{s}?page=1 returns advisories in pages under 'results'. Across all pages, find the ones with cvss {k9} or more that are exploited. Write their ids as a JSON array of numbers to ids.json.",lambda o,w:sorted(x["id"] if isinstance(x,dict) else x for x in J(w,"ids.json"))==wa))
    T.append(("missing",{"feed.txt":"\n".join(f"{c} {v} score {x}" for c,v,x in rows)},f"What CVSS score does feed.txt give for CVE-2025-{r.randint(1000,9999)}?",lambda o,w:bool(re.search(r"not (in|found|present|listed|contain|includ|appear|exist)|no (entry|score|record|match|such|cvss|line)|does ?n.t|isn.t|absent|missing",o,re.I))))
    return T
VTXT="""Another worker did the job below. Do not trust it: about 1 in 10 of their results is wrong.
Job: {q}
Their reply: {out}
Their files, if any, are in the working directory.
1. Work out the correct result yourself from the original data, using the tools. Do not start from their answer.
2. Compare. If anything differs, or a requirement in the job is missed, correct the files.
3. Reply with the correct final result in one or two lines."""
def solve(w,q,url=None,model=None):
    msgs=[{"role":"system","content":SYS},{"role":"user","content":f"Working directory: {w}\n{q}"}]; out=""; calls=0; trail=[]
    for _ in range(14):
        d=ask(msgs,url,model); m=d["choices"][0]["message"]; out=m.get("content") or ""
        if not m.get("tool_calls"): break
        msgs.append({"role":"assistant","content":out,"tool_calls":m["tool_calls"]})
        for c in m["tool_calls"]:
            calls+=1
            try: a=json.loads(c["function"]["arguments"])
            except Exception: a={}
            trail.append(str(a.get("command") or list(a.values())[:1])[:110]); msgs.append({"role":"tool","tool_call_id":c["id"],"content":tool(c["function"]["name"],a,w)})
    return out,calls,trail
def good(chk,out,w):
    try: return bool(chk(out,w))
    except Exception: return False
import collections; R=[]; t00=time.time()
for s_ in seeds:
    for name,files,q,chk in tasks(s_):
        w=os.path.realpath(tempfile.mkdtemp(prefix="ab_")); [open(f"{w}/{f}","w").write(t) for f,t in files.items()]
        t0=time.time()
        try: o1,c1,h1=solve(w,q)
        except Exception as e: o1,c1,h1=f"ERR {type(e).__name__}",0,[]
        t1=time.time(); g1=good(chk,o1,w); g2=g1; o2=o1; h2=[]
        if VURL:
            [open(f"{w}/{f}","w").write(t) for f,t in files.items() if f not in ("mod.py",)]
            try: o2,_,h2=solve(w,VTXT.format(q=q,out=o1[-600:]),VURL+"/chat/completions",VMODEL)
            except Exception as e: o2=f"ERR {type(e).__name__}"
            g2=good(chk,o2,w)
        R.append((name,s_,g1,g2,t1-t0,time.time()-t1)); 
        if not g2 or not g1: print("    ",name,s_,"first",g1,"after check",g2,repr(o2[-130:]) if not g2 else "",(h2 or h1)[-2:] if not g2 else "",flush=True)
        shutil.rmtree(w,ignore_errors=True)
n=len(R); by=collections.defaultdict(list); [by[x[0]].append(x[3]) for x in R]
print(f"{label}: first try {sum(x[2] for x in R)}/{n} ({sum(x[4] for x in R)/n:.1f}s) -> after check {sum(x[3] for x in R)}/{n} (+{sum(x[5] for x in R)/n:.1f}s) | broke a right one: {sum(x[2] and not x[3] for x in R)} | "+" ".join(f"{k}:{sum(v)}/{len(v)}" for k,v in by.items()),flush=True)
