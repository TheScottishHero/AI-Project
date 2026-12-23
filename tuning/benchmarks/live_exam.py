"""cmexam.py ROUNDS profile...  Live questions; truth comes from codemode itself run directly, plus fixed facts."""
import json,os,re,subprocess,sys,time
WIN=os.name=="nt"; HOME=os.path.join(os.environ["LOCALAPPDATA"],"hermes") if WIN else os.path.expanduser("~/.hermes"); HM=os.path.join(HOME,"bin","hermes.exe") if WIN else os.path.expanduser("~/.local/bin/hermes")
PL=os.path.join(HOME,"plugins","codemode","codemode.py")
def cm(name,**i):
    r=subprocess.run([sys.executable,PL,"run",name,"--input",json.dumps(i)],capture_output=True,text=True,encoding="utf-8",stdin=subprocess.DEVNULL); assert r.returncode==0,r.stdout+r.stderr; return json.loads(r.stdout)
def js(code):
    import tempfile; f=tempfile.NamedTemporaryFile("w",suffix=".js",delete=False,encoding="utf-8"); f.write(code); f.close(); r=cm(f.name); os.unlink(f.name); return r
a=cm("exploited-recent",days=30,limit=1); m=cm("exploited-recent",days=60,vendor="Microsoft",limit=1); c=js('return (await api.github.commits({repo:"denoland/deno",limit:2})).map(x=>x.sha.slice(0,7));'); g=js('const k=await api.kev.list({}); return {ap:k.filter(x=>x.vendor==="Apple").length, tot:k.length};'); o=js('return (await api.osv.package({name:"lodash",ecosystem:"npm",version:"4.17.15"})).length;'); ep=js('const s=await api.epss.scores({cves:["CVE-2021-44228","CVE-2023-34362","CVE-2019-0708"]}); return Object.entries(s).sort((a,b)=>b[1].epss-a[1].epss)[0][0];'); b=cm("cve-brief",cves=["CVE-2021-44228"])["items"][0]
W="zero one two three four five six seven eight nine ten eleven twelve".split()
n=lambda x: r"(?<![\d.,-])"+format(x,",").replace(",",",?")+r"(?![\d]|\.\d)"+(r"|\b"+W[x]+r"\b" if x<13 else "")
Q=[("How many vulnerabilities were added to the CISA known exploited list in the last 30 days, and how many are tied to ransomware?",[n(a["total"]),n(int(re.search(r"(\d+) tied",a["answer"])[1]))+r"|\bone\b"]),
("Which vulnerability added to the CISA known exploited list in the last 30 days has the highest EPSS score?",[re.search(r"chance: (CVE\S+)",a["answer"])[1]]),
("How many Microsoft vulnerabilities joined the CISA known exploited list in the last 60 days, and which has the highest EPSS?",[n(m["total"]),re.search(r"chance: (CVE\S+)",m["answer"])[1]]),
("For CVE-2021-44228: CVSS score, is it known to be exploited, and since what date?",[r"10(\.0)?",re.escape(b["exploited_since"])+r"|Dec\w* 10|10 Dec"]),
("What are the short commit hashes of the latest 2 commits on GitHub in denoland/deno?",c),
("How many Apple vulnerabilities are on the CISA known exploited list in total?",[n(g["ap"])]),
("How many known vulnerabilities does the npm package lodash 4.17.15 have according to OSV?",[n(o)]),
("Which has the highest EPSS score: CVE-2021-44228, CVE-2023-34362 or CVE-2019-0708?",[ep])]
if os.environ.get("SETC"):
    L=cm("latest-version",names=["vue"],source="npm")["items"][0]["latest"]; P1=cm("latest-version",names=["flask"],source="pypi")["items"][0]["latest"]; D1=cm("domain-check",domain="github.com")["answer"]; DA=cm("dependency-audit",ecosystem="npm",packages={"lodash":"4.17.15","minimist":"1.2.0","express":"4.16.0"}); AT=js('return (await api.attack.search({query:"T1486"}))[0].name;'); IP=js('return (await api.net.ip({ip:"8.8.8.8"})).network;'); G1=js('return (await api.github.releases({repo:"ollama/ollama",limit:10})).filter(x=>!x.prerelease)[0].tag;'); SU=cm("support-check",product="ubuntu",version="20.04")["answer"]
    vul=[x["name"] for x in DA["packages"] if x["vulnerabilities"]]
    Q=[("What is the newest version of the npm package vue?",[re.escape(L)]),("What is the latest Flask version on PyPI?",[re.escape(P1)]),("When was the domain github.com registered, and does it have a DMARC policy?",["2007|10.{0,12}2007",r"reject|quarantine|yes"]),
    ("My package.json has lodash 4.17.15, minimist 1.2.0 and express 4.16.0. Which of them have known vulnerabilities?",vul),("What is MITRE ATT&CK technique T1486 called?",[re.escape(AT)]),
    ("Who owns the IP address 8.8.8.8?",["google|"+re.escape(IP)]),("Is Ubuntu 20.04 still supported?",[r"not supported|no longer|ended|out of|no\\b|extended|ESM" if "NOT" in SU else r"supported|yes"]),("What is the latest stable release of ollama/ollama on GitHub?",[re.escape(G1.lstrip("v"))]),
    ("Give me the three newest cyber security news headlines.",[r"."]),("Is GitHub having any problems right now?",[r"operational|no |none|incident|degrad|outage"])]
    print("SETC truth:",[w for _,w in Q],flush=True)
if os.environ.get("SETB"):
    B1=cm("exploited-recent",days=14); G=js('const k=await api.kev.list({}); const f=v=>k.filter(x=>x.vendor.toLowerCase().includes(v)).length; return {cisco:f("cisco"), adobe:f("adobe"), rw:k.filter(x=>x.vendor==="Fortinet"&&x.ransomware).length, fo:f("fortinet"), oldest:k.map(x=>x.added).sort()[0]};'); C2=cm("cve-brief",cves=["CVE-2023-4966","CVE-2014-0160"])["items"]; J=js('return (await api.osv.package({name:"django",ecosystem:"PyPI",version:"3.2.0"})).length;'); R2=js('return (await api.github.commits({repo:"ollama/ollama",limit:3})).map(x=>x.sha.slice(0,7));'); E2=js('const s=await api.epss.scores({cves:["CVE-2017-0144","CVE-2020-1472","CVE-2014-0160"]}); return Object.entries(s).sort((a,b)=>b[1].epss-a[1].epss)[0][0];')
    Q=[("In the past two weeks, how many vulnerabilities joined the CISA known exploited list?",[n(B1["total"])]),("Which one of the vulnerabilities CISA added to KEV in the last 14 days is most likely to be exploited?",[re.search(r"chance: (CVE\S+)",B1["answer"])[1]]),
    ("How many Cisco vulnerabilities are there on the CISA KEV list?",[n(G["cisco"])]),("How many Fortinet entries on the CISA known exploited list, and how many of them are tied to ransomware?",[n(G["fo"]),n(G["rw"])]),
    ("What are the CVSS scores of CVE-2023-4966 and CVE-2014-0160?",[re.escape(str(x["score"])) for x in C2]),("How many known vulnerabilities does Django 3.2.0 (PyPI) have in OSV?",[n(J)]),
    ("Give me the last 3 commits (short hash) of ollama/ollama on GitHub.",R2),("Rank CVE-2017-0144, CVE-2020-1472 and CVE-2014-0160 by EPSS. Which is first?",[E2])]
    print("SETB truth:",[w for _,w in Q],flush=True)
print("truth:",a["total"],int(re.search(r"(\d+) tied",a["answer"])[1]),re.search(r"chance: (CVE\S+)",a["answer"])[1],"|",m["total"],re.search(r"chance: (CVE\S+)",m["answer"])[1],"|",b["score"],b["exploited_since"],"|",c,g,o,ep,flush=True)
for p in sys.argv[2:]:
    L=os.path.join(HOME,"profiles",p,"logs","agent.log"); ok=k=used=0; T=0
    for rnd in range(int(sys.argv[1])):
        for q,want in Q:
            p0=os.path.getsize(L); t0=time.time()
            try: out=subprocess.run([HM,"-p",p,"-z",q+" Answer in one or two lines."],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=170,stdin=subprocess.DEVNULL).stdout
            except subprocess.TimeoutExpired: out="TIMEOUT"
            dt=time.time()-t0; T+=dt; f=open(L,encoding="utf-8",errors="replace"); f.seek(p0); log=f.read(); u="tool codemode" in log or "Tool codemode" in log or "codemode" in log
            good=all(re.search(w,out,re.I) for w in want); ok+=good; k+=1; used+=u
            if not good or not u: print("   ","ok " if good else "BAD",p,"used" if u else "NOT USED",f"{dt:.0f}s",q[:60],"=>",repr(out[-230:]) if not good else "",flush=True)
    print(f"{p}: {ok}/{k} right, used code mode {used}/{k}, {T/k:.1f}s each",flush=True)
print("FINISHED",flush=True)
