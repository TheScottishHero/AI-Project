"""Runs every saved script with its own example input. python3 script_test.py"""
import importlib.util,json,os,re,subprocess,sys,concurrent.futures as cf
H=os.path.dirname(os.path.abspath(__file__)); s=importlib.util.spec_from_file_location("cm",os.path.join(H,"codemode.py")); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
X={"exploited-recent":{"days":30,"vendor":"Microsoft"},"kev-count":{"vendor":"Apple"},"new-cves":{"severity":"CRITICAL","days":1,"limit":3},"error-help":{"error":"SwiftUI Modifying state during view update, this will cause undefined behavior","repo":"denoland/deno"},"security-news":{"days":3,"limit":3},"repo-health":{"repo":"denoland/deno"},"board-summary":{},"github-latest":{"repo":"denoland/deno","limit":2},"github-facts":{"repo":"denoland/deno"},"github-releases":{"repo":"jqlang/jq","year":2025}}
def one(n):
    i=X.get(n)
    if i is None: a=m.saved()[n][1].split("Use for:")[0].split("Input:")[1].strip(); i=json.JSONDecoder().raw_decode(a)[0]
    r=subprocess.run([sys.executable,os.path.join(H,"codemode.py"),"run",n,"--input",json.dumps(i)],capture_output=True,text=True,encoding="utf-8"); o=r.stdout
    k=re.search(r'"answer": "((?:[^"\\]|\\.)*)"',o); return n,r.returncode==0 and (bool(k)),(k[1] if k else o.replace("\n"," "))[:210],len(o)
bad=0; N=sorted(m.saved())
with cf.ThreadPoolExecutor(3) as ex:
    for n,ok,o,l in ex.map(one,N): bad+=not ok; print("ok  " if ok else "FAIL",f"{n} [{l}]",o,flush=True)
print(f"{len(N)-bad} of {len(N)} scripts work"); 
for t in ("Write a digest of vulnerabilities CISA added to the known exploited list this week","Make the CVE table columns narrower in the SwiftUI app","Check if our package.json has vulnerable packages","Is Windows Server 2019 still supported?","Write a haiku about rain"): print("hint:",t[:52],"->",[x[1] for x in m.hints(t)])
sys.exit(bool(bad))
