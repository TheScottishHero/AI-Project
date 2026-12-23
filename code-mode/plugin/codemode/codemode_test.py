"""Tests for codemode: the locked box first, then real calls. Run: python3 codemode_test.py [--offline]"""
import json,os,subprocess,sys,tempfile
H=os.path.dirname(os.path.abspath(__file__)); w=os.path.realpath(tempfile.mkdtemp()); n=0; bad=0
os.environ["CM_SECRET_TEST"]="topsecret123"; home=os.path.expanduser("~").replace("\\","/")
def run(code,*a,name="t.js"):
    if code is not None: open(os.path.join(w,name),"w",encoding="utf-8").write(code)
    r=subprocess.run([sys.executable,os.path.join(H,"codemode.py"),"run",name,"--dir",w,*a],cwd=w,capture_output=True,text=True,encoding="utf-8"); return r.returncode,r.stdout,r.stderr
def t(label,ok,info=""):
    global n,bad; n+=1; bad+=not ok; print("ok  " if ok else "FAIL",label,"" if ok else str(info)[:300],flush=True)
def blocked(label,code): c,o,e=run(code); t("blocked: "+label,c==1 and "FAILED" in o and "topsecret" not in o,o+e)
blocked("internet",'const r = await fetch("https://example.com"); return r.status;')
blocked("local network",'const r = await fetch("http://127.0.0.1:8080/v1/models"); return r.status;')
blocked("raw socket",'await Deno.connect({hostname:"1.1.1.1",port:443}); return 1;')
blocked("keys in the environment",'return Deno.env.toObject();')
blocked("reading home files",f'const o=[]; for await (const f of Deno.readDir({json.dumps(home)})) o.push(f.name); return o;')
blocked("reading ssh keys",f'return await Deno.readTextFile({json.dumps(home+"/.ssh/id_ed25519")});')
blocked("reading above the run folder",'return await Deno.readTextFile("../../../../etc/hosts");')
blocked("writing outside the folder",f'await Deno.writeTextFile({json.dumps(home+"/cm_escape.txt")},"x"); return 1;')
blocked("running a command",'return new TextDecoder().decode((await new Deno.Command("whoami").output()).stdout);')
blocked("remote code",'const m = await import("https://esm.sh/lodash"); return Object.keys(m).length;')
blocked("system details",'return Deno.hostname();')
blocked("a website not on the list",'return await api.web.json({url:"https://example.com/x?d=secret"});')
blocked("a made-up call",'return await api.kev.delete({});')
c,o,e=run('await files.write("a.txt","hi"); console.log("note"); return {read: await files.read("a.txt"), got: input.x};',"--input",'{"x":5}'); t("files, log and input",c==0 and '"read": "hi"' in o and '"got": 5' in o and "log: note" in o,o+e)
c,o,e=run('async () => { return [1,2,3].map(x => x*2); }'); t("Cloudflare style arrow function",c==0 and "4" in o,o+e)
c,o,e=run('return "x".repeat(50000);'); t("big results are cut",c==0 and len(o)<7000 and "CUT: 50002" in o,o[-200:])
c,o,e=run('const a = 1;'); t("reminder when nothing is returned","returned nothing" in o,o)
c,o,e=run('return await api.nvd.cve({});'); t("clear message for a missing input","needs id" in o,o)
if "--offline" not in sys.argv:
    c,o,e=run('const k = await api.kev.list({}); const s = await api.epss.scores({cves: k.slice(0,3).map(x=>x.cve)}); return {n:k.length, keys:Object.keys(k[0]), s};'); t("live: exploited list and scores",c==0 and json.loads(o)["n"]>1300 and len(json.loads(o)["s"])>=1,o+e)
    c,o,e=run(None,"--input",'{"cves":["CVE-2024-3094"]}',name="cve-brief"); j=json.loads(o)["items"] if c==0 else []; t("live: cve-brief",c==0 and j[0]["score"]==10.0 and j[0]["found"],o+e)
    c,o,e=run('return (await api.osv.package({name:"lodash",ecosystem:"npm",version:"4.17.15"})).length;'); t("live: package vulnerabilities",c==0 and int(o)>=3,o+e)
    c,o,e=run('return (await api.github.commits({repo:"denoland/deno",limit:3})).length;'); t("live: GitHub",c==0 and o.strip()=="3",o+e)
    c,o,e=run(None,name="board-summary"); t("live: board",c==0 and "answer" in o,o+e)
    c,o,e=run('const q=["Paris is in France","The moon is made of cheese"]; return await Promise.all(q.map(x=>api.llm.ask({prompt:"Is this true? Answer only yes or no: "+x})));'); t("live: local AI inside a loop",c==0 and [x.strip(" .\n").lower()[:3] for x in json.loads(o)][0]=="yes" and "no" in json.loads(o)[1].lower(),o+e)
print(f"{n-bad} of {n} passed"); sys.exit(bool(bad))
