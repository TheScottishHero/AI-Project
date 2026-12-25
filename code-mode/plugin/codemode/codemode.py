#!/usr/bin/env python3
"""codemode - do a multi-step API job in ONE script instead of many tool calls. (Our version of Cloudflare's Code Mode.)
  codemode search WORDS              find the calls and saved scripts you need
  codemode hint "JOB TEXT"           which saved scripts fit this job
  codemode describe NAME             exact inputs, outputs and an example (e.g. nvd.search)
  codemode run FILE.js [--input JSON] [--dir FOLDER]     run your script; only what it returns is printed
  codemode run NAME [--input JSON]   run a saved script
  codemode save NAME RUN_ID "what it does"               keep a script that worked, for every agent
The script is plain JavaScript with await, and must return a value:
  const kev = await api.kev.list({});
  const hot = kev.filter(x => x.vendor === "Microsoft").slice(0, 5);
  return { count: hot.length, hot };
Use Promise.all for parallel calls. Filter, join and count in the script; return only what is needed. input holds --input.
files.read(name) and files.write(name, text) work inside the run folder only. The script has no internet, no other files and no keys:
every api call is made for it from outside. All calls are read-only."""
import concurrent.futures as cf, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse as up, urllib.request as ur
HERE = os.path.dirname(os.path.abspath(__file__)); WIN = os.name == "nt"
HOME = os.environ.get("HERMES_HOME_DIR") or (os.path.join(os.environ["LOCALAPPDATA"], "hermes") if WIN else os.path.expanduser("~/.hermes")); DATA = os.path.join(HOME, "codemode")
def config():
    """codemode/config.json: board_ssh = user@host that holds the main board ("" = this machine); models = local AI servers, tried in order."""
    f = os.path.join(DATA, "config.json"); c = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    return {"board_ssh": "", "models": [{"url": "http://127.0.0.1:11434/v1", "model": "qwen3.5:9b"}], **c}
CONFIG = config()
MAX_OUT, MAX_CALLS, MAX_SECS = 6000, 200, 180

# ---------- outside the box: these run with network and sign-ins, the script never sees either ----------
_lock = threading.Lock()
def turn(host, gap):
    """Wait for this computer's next free slot for a service that limits how often it may be called. Shared by every agent."""
    f = os.path.join(DATA, "slots", re.sub(r"\W", "_", host)); os.makedirs(os.path.dirname(f), exist_ok=True); lock = f + ".lock"; t0 = time.time()
    while True:
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except OSError:
            try:
                if time.time() - os.path.getmtime(lock) > 5: os.remove(lock)
            except OSError: pass
            if time.time() - t0 > 10: return
            time.sleep(0.05)
    try:   # up to 5 calls in any 30 seconds, as NVD allows without a key
        try: used = [x for x in json.load(open(f)) if time.time() - x < gap * 5]
        except (OSError, ValueError): used = []
        wait = max(0, used[-5] + gap * 5 - time.time()) if len(used) >= 5 else 0; used.append(time.time() + wait); json.dump(used[-10:], open(f, "w"))
    finally:
        try: os.remove(lock)
        except OSError: pass
    if wait: time.sleep(wait)
def http(url, body=None, cache=900, gap=0, headers=None, raw=False, tries=4):
    key = hashlib.sha256((url + json.dumps(body, sort_keys=True) + str(raw)).encode()).hexdigest()[:24]; f = os.path.join(DATA, "cache", key + ".json")
    if cache and os.path.exists(f) and time.time() - os.path.getmtime(f) < cache: return json.load(open(f, encoding="utf-8"))
    host = up.urlsplit(url).netloc
    for i in range(tries):
        if gap:
            with _lock: turn(host, gap)
        try:
            q = ur.Request(url, json.dumps(body).encode() if body is not None else None, {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "codemode/1.0", **(headers or {})})
            with ur.urlopen(q, timeout=60) as r: b = r.read(90_000_000); d = b.decode("utf-8", "replace") if raw else json.loads(b)
            if cache: os.makedirs(os.path.dirname(f), exist_ok=True); t = f + str(threading.get_ident()); json.dump(d, open(t, "w", encoding="utf-8")); os.replace(t, f)
            return d
        except urllib.error.HTTPError as e:
            if e.code not in (403, 408, 429, 500, 502, 503, 504) or i == tries - 1: raise ValueError(f"{host} answered HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1: raise ValueError(f"cannot reach {host}: {getattr(e, 'reason', e)}")
        time.sleep(2 ** i * (3 if gap else 1))
def kev(a):
    return [dict(cve=v["cveID"], vendor=v["vendorProject"], product=v["product"], name=v["vulnerabilityName"], added=v["dateAdded"], due=v["dueDate"], ransomware=v.get("knownRansomwareCampaignUse") == "Known", action=v["requiredAction"]) for v in http("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json", cache=3600)["vulnerabilities"]]
def cve_row(v):
    c = v["cve"]; m = c.get("metrics", {}); s = next((m[k][0] for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2") if m.get(k)), None)
    cp = sorted({":".join(x["criteria"].split(":")[3:5]) for n in c.get("configurations", []) for g in n.get("nodes", []) for x in g.get("cpeMatch", [])})
    return dict(cve=c["id"], published=c["published"], modified=c["lastModified"], status=c.get("vulnStatus"), score=s and s["cvssData"]["baseScore"], severity=s and (s["cvssData"].get("baseSeverity") or s.get("baseSeverity")), products=cp[:12], cwe=[d["value"] for w in c.get("weaknesses", []) for d in w["description"]][:4], description=next((d["value"] for d in c["descriptions"] if d["lang"] == "en"), ""), references=[r["url"] for r in c.get("references", [])][:6])
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0?"
def nvd_search(a):
    q = {}; now = time.time()
    if a.get("keyword"): q["keywordSearch"] = a["keyword"]
    if a.get("severity"): q["cvssV3Severity"] = str(a["severity"]).upper()
    if a.get("days"):
        d = min(float(a["days"]), 119); q["pubStartDate"], q["pubEndDate"] = (time.strftime("%Y-%m-%dT%H:%M:00.000", time.gmtime(x)) for x in (now - d * 86400, now))
    if not q: raise ValueError("give at least one of keyword, severity, days")
    out, lim = [], min(int(a.get("limit") or 200), 4000)
    while True:
        d = http(NVD + up.urlencode({**q, "resultsPerPage": min(2000, lim), "startIndex": len(out)}), gap=6.5); out += d["vulnerabilities"]
        if len(out) >= min(lim, d["totalResults"]) or not d["vulnerabilities"]: break
    return {"total": d["totalResults"], "complete": len(out) >= d["totalResults"], "items": [cve_row(v) for v in out[:lim]]}
def nvd_cve(a):
    i = a["id"].upper()
    if not re.fullmatch(r"CVE-\d{4}-\d{4,7}", i): raise ValueError("id must look like CVE-2024-3094")
    try: v = http(NVD + up.urlencode({"cveId": i}), gap=6.5, cache=21600, tries=2)["vulnerabilities"]; return dict(cve_row(v[0]), source="NVD") if v else None
    except ValueError as e:   # NVD busy: the official CVE record has the same facts, except NVD's own score
        if "404" in str(e): return None
        try: d = http("https://cve.circl.lu/api/cve/" + i, tries=2)
        except ValueError as e2:
            if "404" in str(e2): return None
            raise e
        if not d or "containers" not in d: return None   # not in the official CVE list either
        c = d["containers"]; m = [x[k] for p in [c["cna"], *c.get("adp", [])] for x in p.get("metrics", []) for k in ("cvssV4_0", "cvssV3_1", "cvssV3_0") if k in x]
        if not m: raise
        return dict(cve=i, published=d["cveMetadata"].get("datePublished"), modified=d["cveMetadata"].get("dateUpdated"), status="", score=m[0]["baseScore"], severity=m[0].get("baseSeverity"), products=[f"{x.get('vendor', '')}:{x.get('product', '')}".lower() for x in c["cna"].get("affected", [])][:12], cwe=[], description=c["cna"]["descriptions"][0]["value"], references=[r["url"] for r in c["cna"].get("references", [])][:6], source="the CVE record, because NVD is busy")
def epss(a):
    ids, out = [str(x).upper() for x in a["cves"]], {}
    for i in range(0, len(ids), 90):
        for r in http("https://api.first.org/data/v1/epss?limit=100&cve=" + ",".join(ids[i:i + 90]))["data"]: out[r["cve"]] = {"epss": float(r["epss"]), "percentile": float(r["percentile"])}
    return out
def gh(path, **p):
    exe = shutil.which("gh") or "/opt/homebrew/bin/gh"; q = up.urlencode({k: v for k, v in p.items() if v is not None})
    r = subprocess.run([exe, "api", "--method", "GET", path + ("?" + q if q else "")], capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
    if r.returncode: raise ValueError("GitHub: " + r.stderr.strip()[:200])
    return json.loads(r.stdout)
def gh_adv(a):
    return [dict(ghsa=x["ghsa_id"], cve=x["cve_id"], severity=x["severity"], summary=x["summary"], published=x["published_at"], packages=[dict(ecosystem=v["package"]["ecosystem"], name=v["package"]["name"], affected=v["vulnerable_version_range"], fixed=v.get("first_patched_version")) for v in x["vulnerabilities"] if v.get("package")], url=x["html_url"]) for x in gh("/advisories", per_page=min(int(a.get("limit") or 50), 100), severity=a.get("severity"), ecosystem=a.get("ecosystem"), cve_id=a.get("cve"), sort="published")]
def repo(a):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", a["repo"]): raise ValueError("repo must look like owner/name")
    return a["repo"]
def osv(a):
    b = {"package": {"name": a["name"], "ecosystem": a["ecosystem"]}}; 
    if a.get("version"): b["version"] = a["version"]
    return [dict(id=v["id"], aliases=v.get("aliases", []), summary=v.get("summary", ""), published=v.get("published")) for v in http("https://api.osv.dev/v1/query", b).get("vulns", [])]
def local_hermes(): return next((p for p in (os.path.join(HOME, "bin", "hermes.exe"), os.path.join(HOME, "bin", "hermes.cmd"), shutil.which("hermes") or "") if p and os.path.exists(p)), "hermes")
def board(*args):
    """The main board can be on another machine (board_ssh). If that one is off, use this machine's own board."""
    try: return [dict(r, board="main") for r in board_main(*args)]
    except (ValueError, subprocess.TimeoutExpired):
        if not CONFIG["board_ssh"]: raise
    r = subprocess.run([local_hermes(), "kanban", "--board", "default", *args], capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
    if r.returncode: raise ValueError("neither the main board nor this machine's board can be read")
    d = json.loads(r.stdout); return [dict(x, board="this machine (main board offline)") for x in (d if isinstance(d, list) else d.get("tasks", []))]
def board_main(*args):
    c = [os.path.expanduser("~/.local/bin/hermes"), "kanban", "--board", "default", *args]
    far = CONFIG["board_ssh"]
    if far: c = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", far, ".local/bin/hermes", *c[1:]]
    elif WIN: c[0] = local_hermes()
    for i in range(2 if far else 1):
        r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
        if r.returncode == 0: d = json.loads(r.stdout); return d if isinstance(d, list) else d.get("tasks", d)
        time.sleep(3)
    raise ValueError("cannot read the main board: " + r.stderr.strip()[-150:])
def cards(a):
    p = a.get("project"); return [{k: r.get(k) for k in ("id", "title", "status", "assignee", "created_at", "completed_at", "board")} for r in board("list", "--json") if (not p or r["title"].startswith(f"[{p}]")) and (not a.get("status") or r["status"] == a["status"])]
def llm(a):
    b = {"max_tokens": min(int(a.get("max_tokens") or 1500), 4000), "reasoning_effort": "low", "messages": ([{"role": "system", "content": a["system"]}] if a.get("system") else []) + [{"role": "user", "content": str(a["prompt"])[:60000]}]}
    err = "no models in config.json"
    for m in CONFIG["models"]:
        try: return ur_json(m["url"].rstrip("/") + "/chat/completions", {**b, "model": m["model"]})["choices"][0]["message"]["content"]
        except (OSError, ValueError) as e: err = e
    raise ValueError(f"no local model answered: {err}")
def ur_json(u, b):
    with ur.urlopen(ur.Request(u, json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=170) as r: return json.load(r)
def web(a):
    u = up.urlsplit(a["url"]); f = os.path.join(DATA, "allowed-hosts.txt"); ok = [l.strip().lower() for l in open(f)] if os.path.exists(f) else []
    if u.scheme != "https" or (u.hostname or "").lower() not in [x for x in ok if x and not x.startswith("#")]: raise ValueError(f"{u.hostname} is not on the allowed list. The owner can add it to {f}. For a one-off read use api_get.")
    return http(a["url"])
# name: (function, inputs, required, returns, what it is for, example)
API = {
 "kev.list": (kev, "{}", [], "[{cve, vendor, product, name, added:'YYYY-MM-DD', due, ransomware:bool, action}]", "CISA list of vulnerabilities known to be exploited in real attacks", "const k = await api.kev.list({}); return k.filter(x => x.ransomware && x.added >= '2026-12-01');"),
 "nvd.search": (nvd_search, "{keyword?, severity?: 'CRITICAL'|'HIGH'|'MEDIUM'|'LOW', days?: number (max 119), limit?: number (default 200)}", [], "{total, complete:bool, items:[{cve, published, modified, status, score, severity, products:['vendor:product'], cwe, description, references}]}", "search the US national vulnerability database (CVE, CVSS score) by keyword, severity or recent days; gets every page", "const r = await api.nvd.search({severity:'CRITICAL', days:2}); return r.items.map(x => [x.cve, x.score]);"),
 "nvd.cve": (nvd_cve, "{id: 'CVE-2026-1234'}", ["id"], "one item as in nvd.search, or null", "details of one CVE: score, products, description. Slow for many ids: prefer nvd.search", "return await api.nvd.cve({id:'CVE-2024-3094'});"),
 "epss.scores": (epss, "{cves: ['CVE-...', ...]} (any number)", ["cves"], "{'CVE-...': {epss:0-1, percentile:0-1}}  ids without a score are left out", "chance that a CVE will be exploited in the next 30 days", "const s = await api.epss.scores({cves:['CVE-2024-3094']}); return s;"),
 "osv.package": (osv, "{name, ecosystem: 'npm'|'PyPI'|'Go'|'crates.io'|..., version?}", ["name", "ecosystem"], "[{id, aliases, summary, published}]", "known vulnerabilities of an open source package or version", "return await api.osv.package({name:'lodash', ecosystem:'npm', version:'4.17.15'});"),
 "github.advisories": (gh_adv, "{severity?: 'critical'|'high'|'medium'|'low', ecosystem?, cve?, limit? (max 100)}", [], "[{ghsa, cve, severity, summary, published, packages:[{ecosystem, name, affected, fixed}], url}]", "newest GitHub security advisories with fixed versions", "return (await api.github.advisories({severity:'critical', limit:20})).map(x => x.summary);"),
 "github.commits": (lambda a: [dict(sha=x["sha"][:10], when=x["commit"]["author"]["date"], author=x["commit"]["author"]["name"], message=x["commit"]["message"].split("\n")[0]) for x in gh(f"/repos/{repo(a)}/commits", per_page=min(int(a.get("limit") or 30), 100), sha=a.get("branch"), since=a.get("since"))], "{repo:'owner/name', branch?, since?: ISO time, limit?}", ["repo"], "[{sha, when, author, message}]", "recent commits of a GitHub repository", "return await api.github.commits({repo:'denoland/deno', limit:5});"),
 "github.pulls": (lambda a: [dict(number=x["number"], title=x["title"], state=x["state"], branch=x["head"]["ref"], updated=x["updated_at"], draft=x["draft"]) for x in gh(f"/repos/{repo(a)}/pulls", per_page=min(int(a.get("limit") or 30), 100), state=a.get("state") or "open")], "{repo:'owner/name', state?: 'open'|'closed'|'all', limit?}", ["repo"], "[{number, title, state, branch, updated, draft}]", "pull requests of a GitHub repository", "return await api.github.pulls({repo:'denoland/deno'});"),
 "github.runs": (lambda a: [dict(id=x["id"], name=x["name"], branch=x["head_branch"], status=x["status"], result=x["conclusion"], when=x["created_at"]) for x in gh(f"/repos/{repo(a)}/actions/runs", per_page=min(int(a.get("limit") or 20), 100), branch=a.get("branch"))["workflow_runs"]], "{repo:'owner/name', branch?, limit?}", ["repo"], "[{id, name, branch, status, result, when}]", "GitHub build and test (CI) results", "return (await api.github.runs({repo:'denoland/deno'})).filter(x => x.result === 'failure');"),
 "board.cards": (cards, "{project?, status?: 'todo'|'ready'|'running'|'done'|'blocked'}", [], "[{id, title, status, assignee, created_at, completed_at, board}] (times in unix seconds; board says if the main board was offline and the local one was used)", "read the kanban board: tasks and their status. To create cards use make_cards.py", "const c = await api.board.cards({}); return c.filter(x => x.status === 'blocked');"),
 "llm.ask": (llm, "{prompt, system?, max_tokens?}", ["prompt"], "text", "ask your local AI model to judge, summarise or classify text inside a loop (about 2 s each, at most 2 at a time)", "return await api.llm.ask({prompt:'One line summary: ' + text});"),
 "web.json": (web, "{url}", ["url"], "the JSON at that address", "read JSON from a website on the allowed list", "return await api.web.json({url:'https://example.com/data.json'});"),
}
def load_more():
    """Add every connector file next to this one, and any in the user's codemode/connectors folder."""
    import importlib.util
    for f in sorted(glob.glob(os.path.join(HERE, "codemode_connectors", "*.py")) + glob.glob(os.path.join(DATA, "connectors", "*.py"))):
        spec = importlib.util.spec_from_file_location("cm_" + os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec); m.http, m.gh, m.CONFIG = http, gh, CONFIG
        try: spec.loader.exec_module(m); API.update(m.CALLS)
        except Exception as e: print(f"warning: connector {os.path.basename(f)} not loaded: {e}", file=sys.stderr)
load_more()
BOX = r"""
const dec = new TextDecoder(), enc = new TextEncoder(), wait = new Map(); let n = 0, buf = "", first;
const send = m => { const b = enc.encode(JSON.stringify(m) + "\n"); let o = 0; while (o < b.length) o += Deno.stdout.writeSync(b.subarray(o)); };
const start = new Promise(r => first = r);
(async () => { for await (const c of Deno.stdin.readable) { buf += dec.decode(c, {stream:true}); let i; while ((i = buf.indexOf("\n")) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1);
  if (m.code !== undefined) first(m); else { const w = wait.get(m.id); wait.delete(m.id); m.error ? w[1](new Error(m.error)) : w[0](m.value); } } } })();
const { code, input, names } = await start;
const call = (name, a) => new Promise((ok, no) => { const id = ++n; wait.set(id, [ok, no]); send({ call: name, id, args: a ?? {} }); });
const api = {}; for (const x of names) { const [a, b] = x.split("."); (api[a] ??= {})[b] = v => call(x, v); }
for (const k of Object.keys(api)) api[k] = new Proxy(api[k], { get: (t, p) => t[p] ?? (typeof p === "string" && p !== "then" ? () => { throw new Error(`api.${k}.${p} does not exist; it has ${Object.keys(t).join(", ")}`); } : undefined) });
const safe = f => { if (!/^[\w][\w .\-]*$/.test(f)) throw new Error("files: use a plain file name in the run folder"); return f; };
const files = { read: f => Deno.readTextFile(safe(f)), write: (f, t) => Deno.writeTextFile(safe(f), typeof t === "string" ? t : JSON.stringify(t, null, 1)) };
const log = []; for (const k of ["log", "info", "warn", "error", "debug"]) console[k] = (...a) => log.push(a.map(x => typeof x === "string" ? x : JSON.stringify(x)).join(" ").slice(0, 500));
try { const F = Object.getPrototypeOf(async function () {}).constructor; const src = code.trim().replace(/;\s*$/, "");
  const fn = /^(async\s*)?(\([^)]*\)|\w+)\s*=>|^async\s+function/.test(src) ? new F("api", "files", "input", `return (${src})(input)`) : new F("api", "files", "input", code);
  const v = await fn(api, files, input); send({ done: true, value: v === undefined ? null : v, log, empty: v === undefined }); }
catch (e) { send({ done: true, failed: String(e?.message ?? e).slice(0, 900), log }); }
Deno.exit(0);
"""
def deno():
    for p in (shutil.which("deno"), "/opt/homebrew/bin/deno", os.path.expanduser("~/.deno/bin/deno" + (".exe" if os.name == "nt" else "")), *glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", "/x"), "Microsoft", "WinGet", "Packages", "DenoLand.Deno*", "deno.exe"))):
        if p and os.path.exists(p): return p
    sys.exit("error: Deno is not installed on this machine")
def execute(code, inp, folder):
    box = os.path.join(DATA, "box.js"); os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(box) or open(box, encoding="utf-8").read() != BOX: open(box, "w", encoding="utf-8").write(BOX)
    folder = os.path.realpath(folder); env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "TMPDIR")}; env.update(DENO_DIR=os.path.join(DATA, "deno"), NO_COLOR="1", DENO_NO_UPDATE_CHECK="1")
    p = subprocess.Popen([deno(), "run", "--no-prompt", "--no-remote", "--no-npm", "--no-config", "--no-lock", "--v8-flags=--max-old-space-size=1024", "--allow-read=" + folder, "--allow-write=" + folder, box], cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    errs = []; threading.Thread(target=lambda: errs.append(p.stderr.read()), daemon=True).start()
    late = threading.Event(); t = threading.Timer(MAX_SECS, lambda: (late.set(), p.kill())); t.start(); wl, calls, llms = threading.Lock(), [], threading.Semaphore(2)
    def say(m):
        with wl:
            try: p.stdin.write((json.dumps(m) + "\n").encode()); p.stdin.flush()
            except OSError: pass
    def serve(m):
        t0 = time.time(); n = m["call"]
        try:
            if n not in API: raise ValueError(f"no such call {n}")
            a = m["args"] if isinstance(m["args"], dict) else {}; miss = [x for x in API[n][2] if a.get(x) in (None, "")]
            if miss: raise ValueError(f"{n} needs {', '.join(miss)}; inputs are {API[n][1]}")
            if n == "llm.ask":
                with llms: v = API[n][0](a)
            else: v = API[n][0](a)
            say({"id": m["id"], "value": v}); calls.append(f"{n} {time.time() - t0:.1f}s")
        except Exception as e: say({"id": m["id"], "error": f"{n}: {e if isinstance(e, ValueError) else type(e).__name__ + ' ' + str(e)}"[:600]}); calls.append(f"{n} FAILED")
    say({"code": code, "input": inp, "names": list(API)}); out = None; k = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for line in p.stdout:
            m = json.loads(line)
            if m.get("done"): out = m; break
            k += 1
            if k > MAX_CALLS: say({"id": m["id"], "error": f"over {MAX_CALLS} calls in one run"}); continue
            ex.submit(serve, m)
        t.cancel(); p.kill(); p.wait()
    if out is None: out = {"failed": f"stopped after {MAX_SECS} s" if late.is_set() else "the script crashed: " + (errs[0] if errs else b"").decode(errors="replace")[-400:], "log": []}
    return out, calls
def saved():
    r = {}
    for d in (os.path.join(HERE, "codemode_scripts"), os.path.join(DATA, "saved")):
        for f in glob.glob(os.path.join(d, "*.js")):
            s = open(f, encoding="utf-8").read(); r[os.path.basename(f)[:-3]] = (f, s.split("\n", 1)[0].lstrip("/ ").strip(), s)
    return r
def hints(text, most=3):
    """Saved scripts whose 'Use for' words appear in a job description, best first."""
    t = " " + re.sub(r"[^a-z0-9.-]+", " ", text.lower()) + " "; out = []
    for n, (_, about, _) in saved().items():
        words = [w.strip().lower() for w in about.split("Use for:")[1].split(",")] if "Use for:" in about else []
        score = sum(len(w.split()) + 1 for w in words if (w in t if w.endswith("-") else re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(s|es)?(?![a-z0-9])", t))) + 4 * (n in t)
        if score: out.append((score, n, about.split("Use for:")[0].strip()))
    return sorted(out, key=lambda x: (-x[0], x[1]))[:most]
def main():
    a = sys.argv[1:]
    for st in (sys.stdout, sys.stderr): st.reconfigure(encoding="utf-8")
    if len(a) >= 2 and a[0] == "search":
        w = [x for x in re.findall(r"[a-z0-9]+", " ".join(a[1:]).lower()) if len(x) > 1]; hits = []
        for n, v in API.items(): hits.append((sum((3 if x in n else 0) + (x in (v[4] + v[1] + v[3]).lower()) for x in w), "api." + n, v[4]))
        for n, v in saved().items(): hits.append((sum((3 if x in n else 0) + (x in v[1].lower()) for x in w), "saved script " + n, v[1]))
        hits = sorted((h for h in hits if h[0]), key=lambda h: -h[0])[:7]
        print("\n".join(f"{n}: {t}" for _, n, t in hits) or "nothing matches. Everything there is: " + ", ".join([*API, *saved()])); print("\nNext: codemode describe NAME"); return
    if len(a) >= 2 and a[0] == "hint":
        for _, n, about in hints(" ".join(a[1:])): print(f"{n}: {about}")
        return
    if len(a) == 2 and a[0] == "describe":
        n = re.sub(r"^api\.", "", a[1])
        many = [x for x in API if x == n or x.split(".")[0] == n]
        for x in many: v = API[x]; print(f"await api.{x}({v[1]})\n  gives {v[3]}\n  {v[4]}\n  example: {v[5]}\n")
        if n in saved(): print(f"saved script {n}: {saved()[n][1]}\nrun it: codemode run {n}\n" + saved()[n][2])
        elif not many: sys.exit(f"no {n}. There is: " + ", ".join([*API, *saved()]))
        return
    if len(a) >= 2 and a[0] == "run":
        o = dict(zip(a[2::2], a[3::2]))
        if len(a) % 2 or set(o) - {"--input", "--dir"}: sys.exit("usage: codemode run FILE.js|NAME [--input JSON] [--dir FOLDER]")
        try: inp = json.loads(o.get("--input", "{}"))
        except ValueError: sys.exit("error: --input is not valid JSON")
        if a[1].endswith(".js") and os.path.exists(a[1]): code = open(a[1], encoding="utf-8").read()
        elif a[1] in saved(): code = saved()[a[1]][2]
        else: sys.exit(f"error: no file or saved script {a[1]}")
        rid = time.strftime("%m%d%H%M%S") + os.urandom(2).hex(); rd = os.path.join(DATA, "runs", rid); os.makedirs(rd); folder = o.get("--dir") or os.getcwd()
        if not os.path.isdir(folder) or os.path.realpath(folder) in (os.path.realpath(os.path.expanduser("~")), os.path.realpath(os.sep)): folder = rd
        for old in sorted(glob.glob(os.path.join(DATA, "runs", "*")))[:-60]: shutil.rmtree(old, ignore_errors=True)
        t0 = time.time(); out, calls = execute(code, inp, folder); ok = "failed" not in out
        open(os.path.join(rd, "script.js"), "w", encoding="utf-8").write(code); json.dump({"ok": ok, "calls": calls, "seconds": round(time.time() - t0, 1)}, open(os.path.join(rd, "run.json"), "w"))
        if out["log"]: print("log:", "\n".join(out["log"])[:1200])
        if not ok: print("FAILED:", out["failed"]); print("calls:", ", ".join(calls)[:400] or "none"); sys.exit(1)
        s = json.dumps(out["value"], indent=1, ensure_ascii=False)
        if len(s) > MAX_OUT:
            f = os.path.join(rd, "result.json"); open(f, "w", encoding="utf-8").write(s); s = s[:MAX_OUT] + f"\n--- CUT: {len(s)} characters. Everything is in {f}. Better: return less. ---"
        print(s)
        if out.get("empty"): print("(the script returned nothing: end it with return ...)")
        print(f"[run {rid}: {len(calls)} calls, {time.time() - t0:.1f}s]", file=sys.stderr); return
    if len(a) == 4 and a[0] == "save":
        n, rid, about = a[1:]; rd = os.path.join(DATA, "runs", rid)
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,40}", n): sys.exit("error: name must be lowercase words joined by -")
        if n in API or os.path.exists(os.path.join(HERE, "codemode_scripts", n + ".js")): sys.exit("error: that name is taken")
        if not os.path.exists(os.path.join(rd, "run.json")) or not json.load(open(os.path.join(rd, "run.json")))["ok"]: sys.exit("error: only a run that worked can be saved")
        os.makedirs(os.path.join(DATA, "saved"), exist_ok=True); s = open(os.path.join(rd, "script.js"), encoding="utf-8").read()
        open(os.path.join(DATA, "saved", n + ".js"), "w", encoding="utf-8").write("// " + " ".join(about.split())[:200] + "\n" + s); print(f"saved. Any agent can now use: codemode run {n}"); return
    print(__doc__); sys.exit(0 if a[:1] in (["--help"], ["-h"]) else 2)
if __name__ == "__main__": main()
