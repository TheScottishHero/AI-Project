import http.server,json,subprocess,sys,threading,os,tempfile
D=sys.argv[1] if len(sys.argv)>1 else os.path.dirname(os.path.abspath(__file__)); hits={}; auth=[]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s):
        import urllib.parse as u; p=u.urlsplit(s.path); q=u.parse_qs(p.query); hits[s.path]=hits.get(s.path,0)+1; auth.append(s.headers.get("Authorization"))
        code,b=200,None
        if p.path=="/items":
            pg=int(q.get("page",["1"])[0])
            if pg==2 and hits[s.path]==1: code,b=503,{}
            else: b={"data":[{"id":i,"score":i*1.5,"v":"x" if i%2 else "y"} for i in range(pg*3-2,pg*3+1)] if pg<=3 else [],"next":f"/items?page={pg+1}" if pg<3 else None}
        elif p.path.startswith("/item/"): code,b=(404,{}) if p.path.endswith("99") else (200,{"id":p.path[6:]})
        else: code,b=404,{}
        d=json.dumps(b).encode(); s.send_response(code); s.send_header("Content-Length",str(len(d))); s.end_headers(); s.wfile.write(d)
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); B=f"http://127.0.0.1:{srv.server_port}"
w=tempfile.mkdtemp(); 
def run(t,*a,env=None): r=subprocess.run([sys.executable,f"{D}/{t}",*a],cwd=w,capture_output=True,text=True,env={**os.environ,**(env or {})}); return r.returncode,r.stdout+r.stderr
J=lambda f:json.load(open(f"{w}/{f}"))
c,o=run("api_get.py",B+"/items?page={page}","--items","data","--out","a.json"); assert c==0 and len(J("a.json"))==9,o
c,o=run("api_get.py",B+"/items","--items","data","--next","next","--out","b.json"); assert J("b.json")==J("a.json"),o
c,o=run("api_get.py",B+"/item/{id}","--ids","4,8,99","--out","c.json"); assert c==1 and len(J("c.json"))==2 and "99: HTTP 404" in o,o
c,o=run("api_get.py",B+"/items?page={page}","--items","data","--max-pages","2","--out","d.json"); assert "STOPPED" in o,o
c,o=run("api_get.py",B+"/items","--items","nope","--out","e.json"); assert c and "keys are" in o,o
c,o=run("api_get.py","http://example.com","--out","e.json"); assert c and "only https" in o,o
c,o=run("api_get.py",B+"/items","--bearer-env","TK","--out","f.json",env={"TK":"s3cr3t"}); assert c==0 and "s3cr3t" not in o and auth[-1]=="Bearer s3cr3t",o
c,o=run("rows.py","a.json","--where","score>=6","--where","v=x","--sort=-score","--select","id,s=score","--out","g.json"); assert J("g.json")==[{"id":9,"s":13.5},{"id":7,"s":10.5},{"id":5,"s":7.5}],o
open(w+"/f.txt","w").write("A | Red Hat x | score 7.3\nB | Lucee x | score 9.9\nC | Hanko x | score 3\njunk\n")
c,o=run("rows.py","f.txt","--regex",r"(?P<c>\w) \| (?P<v>.+?) x \| score (?P<s>[\d.]+)","--where","s>=7","--sort=-s"); assert '"Lucee"' in o and '"Red Hat"' in o and "Hanko" not in o and "1 lines did not fit" in o,o
c,o=run("rows.py","a.json","--group","v","--sum","score","--sort=-score"); assert json.loads(o[:o.rindex("]")+1])[0]=={"v":"x","count":5,"score":37.5},o
c,o=run("rows.py","a.json","--where","v=y","--count"); assert o.startswith("4\n"),o
c,o=run("api_get.py",B+"/items?page=1","--where","score>=6","--where","v=x","--values","id","--out","h.json"); assert c==0 and J("h.json")==[5,7,9] and "read 9 items, 3 match" in o,o
open(w+"/t.json","w").write('[{"id":1,"on":true},{"id":2,"on":false},{"id":3,"on":true}]')
c,o=run("rows.py","t.json","--where","on=true","--values","id"); assert json.loads(o[:o.rindex("]")+1])==[1,3],o
c,o=run("rows.py","t.json","--where","on=false","--count"); assert o.startswith("1\n"),o
c,o=run("rows.py","t.json","--where","off=true"); assert c and "the fields are id, on" in o,o
print("kit tests: 15 passed")
