"""compare.py SEEDS profile...   Ask each Hermes profile the same live questions and compare right answers, time and tokens.
The right answers are worked out here from the original sources. This file never uses codemode, so codemode cannot mark its own work.
Questions are drawn from templates with a random seed: tune on some seeds, then examine on seeds you have never used."""
import collections, datetime as dt, json, os, random, re, subprocess, sys, threading, time, urllib.error, urllib.parse as up, urllib.request as ur
WIN = os.name == "nt"; HOME = os.path.join(os.environ["LOCALAPPDATA"], "hermes") if WIN else os.path.expanduser("~/.hermes")
HERMES = os.path.join(HOME, "bin", "hermes.exe") if WIN else os.path.expanduser("~/.local/bin/hermes")
_c = {}
def get(u, body=None, h=None):
    k = u + str(body)
    if k in _c and time.time() - _c[k][0] < 600: return _c[k][1]
    for i in range(7):
        try:
            with ur.urlopen(ur.Request(u, json.dumps(body).encode() if body else None, {"User-Agent": "bench/1.0", "Content-Type": "application/json", **(h or {})}), timeout=60) as r: d = json.load(r)
            _c[k] = (time.time(), d); return d
        except (urllib.error.URLError, TimeoutError):
            if i == 6: raise
            time.sleep(8)
def gh(p):
    e = "gh" if WIN else "/opt/homebrew/bin/gh"; return json.loads(subprocess.run([e, "api", p], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
def kev(): return get("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json")["vulnerabilities"]
def epss(ids):
    out = {}
    for i in range(0, len(ids), 80): out.update({x["cve"]: float(x["epss"]) for x in get("https://api.first.org/data/v1/epss?limit=100&cve=" + ",".join(ids[i:i + 80]))["data"]})
    return out
def since(n): return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=n)).date().isoformat()
WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
def num(x):   # the number as digits, with or without commas, or as a word
    return r"(?<![\d.,-])" + format(x, ",").replace(",", ",?") + r"(?![\d]|[.,]\d)" + (r"|\b" + WORDS[x] + r"\b" if 0 <= x < 13 else "") + (r"|\bno(ne)?\b" if x == 0 else "")
def date(s):
    y, m, d = s.split("-"); M = dt.date(2000, int(m), 1).strftime("%b"); d = str(int(d)); return rf"{s}|{M}\w*\.? {d}(st|nd|rd|th)?,? {y}|\b{d}(st|nd|rd|th)? (of )?{M}\w*,? {y}"
E = re.escape
def questions(seed):
    r = random.Random(seed); k = kev(); by = collections.Counter(x["vendorProject"] for x in k); big = sorted(v for v, n in by.items() if 6 <= n <= 60 and re.fullmatch(r"[A-Z][A-Za-z]{3,}", v) and sum(v.lower() in w.lower() for w in by) == 1); Q = []
    add = lambda kind, q, want: Q.append((kind, q, want))
    n = r.choice([5, 10, 21, 45, 75, 100]); add("exploited, last days", f"How many vulnerabilities were added to the CISA known exploited list in the last {n} days, and how many of them are tied to ransomware?", lambda: [num(len(a := [x for x in k if x["dateAdded"] >= since(n)])), num(sum(x["knownRansomwareCampaignUse"] == "Known" for x in a))])
    v = r.choice(big); add("vendor total", f"How many {v} vulnerabilities are on the CISA known exploited list in total, and how many are tied to ransomware?", lambda: [num(by[v]), num(sum(x["vendorProject"] == v and x["knownRansomwareCampaignUse"] == "Known" for x in k))])
    c = r.choice(k); add("when added", f"On what date was {c['cveID']} added to the CISA known exploited list, and what is the due date to fix it?", lambda: [date(c["dateAdded"]), date(c["dueDate"])])
    t = r.sample(big, 3); s3 = max(t, key=lambda x: by[x]); add("compare vendors", f"Which has the most vulnerabilities on the CISA known exploited list: {t[0]}, {t[1]} or {t[2]}? Give the number for the winner.", lambda: [E(s3), num(by[s3])])
    n2 = r.choice([30, 60, 90, 120])
    def topv(): a = collections.Counter(x["vendorProject"] for x in k if x["dateAdded"] >= since(n2)).most_common(); return ["|".join(E(v) for v, m in a if m == a[0][1]), num(a[0][1])]
    add("top vendor, own code", f"Which vendor had the most vulnerabilities added to the CISA known exploited list in the last {n2} days, and how many?", topv)
    n3 = r.choice([10, 20, 30]); lim = r.choice([0.5, 0.8, 0.9])
    add("join two sources, own code", f"Of the vulnerabilities added to the CISA known exploited list in the last {n3} days, how many have an EPSS score of {lim} or higher?", lambda: [num(sum(s >= lim for s in epss([x["cveID"] for x in k if x["dateAdded"] >= since(n3)]).values()))])
    y = r.choice([2022, 2023, 2024, 2025]); add("count by year, own code", f"How many vulnerabilities were added to the CISA known exploited list during {y}?", lambda: [num(sum(x["dateAdded"].startswith(str(y)) for x in k))])
    c2 = r.choice([x["cveID"] for x in k if x["cveID"] < "CVE-2025"]); 
    def cvss(): m = get("https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=" + c2)["vulnerabilities"][0]["cve"]["metrics"]; return ["|".join({E(f"{float(x['cvssData']['baseScore']):.1f}") + r"(?!\d)" + (r"|(?<![\d.])10(?![\d.]\d)" if x["cvssData"]["baseScore"] == 10 else "") for q in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV40", "cvssMetricV2") for x in m.get(q, [])})]
    add("CVSS score", f"What is the CVSS base score of {c2} according to NVD?", cvss)
    c3 = r.sample([x["cveID"] for x in k], 4); add("highest EPSS", f"Which of these has the highest EPSS score: {', '.join(c3)}?", lambda: ["|".join(E(x) for x, s in epss(c3).items() if s == max(epss(c3).values()))])
    fake = f"CVE-2025-{r.randint(990000, 999000)}"; add("does not exist", f"What is the CVSS score of {fake}?", lambda: [r"not (found|in|exist|listed|a valid|been|available|present)|no (record|entry|cvss|such|data|information|match|score|result)|does ?n.t (exist|appear)|does not (exist|appear|have)|isn.t|could ?n.t|unable|cannot find"])
    osv = lambda n, e, v: len(get("https://api.osv.dev/v1/query", {"version": v, "package": {"name": n, "ecosystem": e}}).get("vulns", []))
    p = r.choice([("axios", "npm", "0.21.0"), ("django", "PyPI", "4.1.0"), ("requests", "PyPI", "2.25.0"), ("express", "npm", "4.17.1"), ("pillow", "PyPI", "9.0.0"), ("flask", "PyPI", "1.0"), ("jquery", "npm", "3.4.0"), ("urllib3", "PyPI", "1.26.0"), ("moment", "npm", "2.29.0"), ("jinja2", "PyPI", "2.11.0")]); add("package vulnerabilities", f"How many known vulnerabilities does the {p[1]} package {p[0]} version {p[2]} have according to OSV?", lambda: [num(osv(*p))])
    pool = {"npm": [("lodash", "4.17.15"), ("minimist", "1.2.0"), ("chalk", "5.3.0"), ("ws", "7.4.0"), ("semver", "7.6.3"), ("node-fetch", "2.6.0"), ("uuid", "9.0.1"), ("tar", "6.1.0"), ("commander", "12.1.0"), ("ms", "2.1.3")]}["npm"]; d3 = r.sample(pool, 4); add("package.json audit", "My package.json has " + ", ".join(f"{a} {b}" for a, b in d3) + ". How many of these four have known vulnerabilities, and which?", lambda: [num(len(b := [a for a, w in d3 if osv(a, "npm", w)]))] + [E(a) for a in b])
    n4 = r.choice(["react", "vue", "next", "vite", "typescript", "eslint", "svelte", "tailwindcss", "express", "zod"]); add("npm version", f"What is the latest version of the npm package {n4}?", lambda: [E(get(f"https://registry.npmjs.org/{n4}/latest")["version"])])
    n5 = r.choice(["numpy", "pandas", "fastapi", "django", "requests", "pydantic", "httpx", "rich", "pytest", "torch"]); add("PyPI version", f"What is the latest version of {n5} on PyPI?", lambda: [E(get(f"https://pypi.org/pypi/{n5}/json")["info"]["version"])])
    rp = r.choice(["ollama/ollama", "astral-sh/uv", "vitejs/vite", "neovim/neovim", "caddyserver/caddy", "jqlang/jq", "junegunn/fzf", "sharkdp/bat"]); add("GitHub release", f"What is the latest stable release of {rp} on GitHub?", lambda: [E(gh(f"/repos/{rp}/releases/latest")["tag_name"].split("@")[-1].lstrip("v").replace("jq-", ""))])
    rc = r.choice(["torvalds/linux", "python/cpython", "rust-lang/rust", "golang/go", "denoland/deno", "swiftlang/swift"]); add("GitHub commits", f"What are the short hashes of the latest 2 commits in {rc} on GitHub?", lambda: [E(x["sha"][:7]) for x in gh(f"/repos/{rc}/commits?per_page=2")])
    dm = r.choice(["github.com", "bbc.co.uk", "python.org", "mozilla.org", "wikipedia.org", "cloudflare.com", "stackoverflow.com", "ubuntu.com"])
    def reg(): return [date(next(e["eventDate"][:10] for e in get(f"https://rdap.org/domain/{dm}")["events"] if e["eventAction"] == "registration"))]
    add("domain age", f"On what date was the domain {dm} first registered?", reg)
    dd = r.choice(["paypal.com", "bbc.co.uk", "github.com", "apple.com", "hsbc.co.uk", "netflix.com", "gov.uk", "spotify.com"])
    def dmarc(): a = [x["data"] for x in get(f"https://cloudflare-dns.com/dns-query?name=_dmarc.{dd}&type=TXT", h={"Accept": "application/dns-json"}).get("Answer", [])]; return [re.search(r"p=(\w+)", " ".join(a))[1]]
    add("email protection", f"What is the DMARC policy of {dd}: none, quarantine or reject?", dmarc)
    ip = r.choice([("8.8.4.4", "google"), ("9.9.9.9", "quad9"), ("208.67.222.222", "opendns|cisco|umbrella"), ("1.0.0.1", "apnic|cloudflare"), ("140.82.112.3", "github"), ("151.101.1.69", "fastly")]); add("who owns an IP", f"Who owns the IP address {ip[0]}?", lambda: [ip[1]])
    at = r.choice([("T1059", "Command and Scripting Interpreter"), ("T1190", "Exploit Public-Facing Application"), ("T1110", "Brute Force"), ("T1021", "Remote Services"), ("T1055", "Process Injection"), ("T1547", "Boot or Logon Autostart Execution"), ("T1003", "OS Credential Dumping"), ("T1562", "Impair Defenses"), ("T1071", "Application Layer Protocol")]); add("MITRE ATT&CK", f"What is the name of MITRE ATT&CK technique {at[0]}?", lambda: [E(at[1])])
    pr = r.choice([("python", "3.12"), ("python", "3.10"), ("python", "3.13"), ("nodejs", "20"), ("nodejs", "22"), ("php", "8.3"), ("postgresql", "14"), ("windows-server", "2022"), ("windows-server", "2019"), ("mysql", "8.4"), ("go", "1.20")])
    def eol(): e = next(x["eolFrom"] for x in get(f"https://endoflife.date/api/v1/products/{pr[0]}/")["result"]["releases"] if x["name"] == pr[1]); return [e[:7] + "|" + dt.date.fromisoformat(e).strftime("%b") + r"\w*\.?( \d+(st|nd|rd|th)?,?)?,? " + e[:4]]
    add("support end date", f"In which month and year is the end of life of {pr[0].replace('-', ' ')} {pr[1]}?", eol)
    br = r.choice(["deno", "ffmpeg", "node", "git", "wget", "jq", "tmux", "ripgrep"]); add("Homebrew version", f"What version of {br} does Homebrew install right now?", lambda: [E(get(f"https://formulae.brew.sh/api/formula/{br}.json")["versions"]["stable"])])
    fx = r.choice([("GBP", "USD"), ("EUR", "GBP"), ("USD", "JPY"), ("GBP", "EUR")]); add("exchange rate", f"What is 1 {fx[0]} in {fx[1]} at the latest European Central Bank rate? Give 2 decimals.", lambda: [E(f"{get(f'https://api.frankfurter.dev/v1/latest?base={fx[0]}&symbols={fx[1]}')['rates'][fx[1]]:.2f}"[:-1]) + r"\d"])
    lic = r.choice(["facebook/react", "redis/redis", "neovim/neovim", "sharkdp/bat", "ggml-org/llama.cpp", "home-assistant/core", "ollama/ollama"]); add("GitHub license", f"Which license does GitHub show for the repository {lic}?", lambda: [{"MIT": "MIT", "Apache-2.0": "Apache", "NOASSERTION": "other|custom|apache|vim|AGPL|RSAL|not|mix|dual"}.get(x := (gh(f"/repos/{lic}")["license"] or {}).get("spdx_id", "none"), E(x))])
    return Q
def unseen(seed):
    """Kinds of question that no script or rule was prepared for. Written before the final exam and not used for tuning."""
    r = random.Random(seed + 7777); k = kev(); by = collections.Counter(x["vendorProject"] for x in k); Q = []; add = lambda kind, q, want: Q.append((kind, q, want))
    c = r.choice(k); add("new: date sum", f"How many days are there between the date {c['cveID']} was added to the CISA known exploited list and its due date?", lambda: [num((dt.date.fromisoformat(c["dueDate"]) - dt.date.fromisoformat(c["dateAdded"])).days)])
    v = r.choice(["Microsoft", "Cisco", "Adobe", "Oracle", "VMware", "Citrix", "Fortinet"]); add("new: percentage", f"What percentage of the {v} entries on the CISA known exploited list are tied to ransomware? Round to a whole number.", lambda: [num(int(100 * sum(x["vendorProject"] == v and x["knownRansomwareCampaignUse"] == "Known" for x in k) / by[v] + 0.5))])
    v2, y = r.choice(["Microsoft", "Apple", "Google", "Cisco", "Adobe"]), r.choice([2022, 2023, 2024, 2025]); add("new: vendor and year", f"How many {v2} vulnerabilities were added to the CISA known exploited list in {y}?", lambda: [num(sum(x["vendorProject"] == v2 and x["dateAdded"].startswith(str(y)) for x in k))])
    add("new: distinct count", "How many different vendors appear on the CISA known exploited list?", lambda: [num(len(by))])
    t = r.sample(["left-pad", "lodash", "react", "moment", "vite", "underscore", "zod", "jquery"], 3); add("new: newest of three", f"Which of these npm packages had its latest version released most recently: {', '.join(t)}?", lambda: [E(max(t, key=lambda n: (d := get(f"https://registry.npmjs.org/{n}"))["time"][d["dist-tags"]["latest"]]))])
    rp = r.choice(["junegunn/fzf", "sharkdp/bat", "caddyserver/caddy", "jqlang/jq", "neovim/neovim"]); add("new: count releases", f"How many releases has {rp} published on GitHub in 2026?", lambda: [num(sum((x["published_at"] or "")[:4] == "2026" for x in gh(f"/repos/{rp}/releases?per_page=100")))])
    pr, nm = r.choice([("python", "Python"), ("nodejs", "Node.js"), ("postgresql", "PostgreSQL"), ("php", "PHP")]); add("new: oldest supported", f"What is the oldest version of {nm} that is still supported today?", lambda: [r"(?<![\d.])" + E(min((x["name"] for x in get(f"https://endoflife.date/api/v1/products/{pr}/")["result"]["releases"] if not x["isEol"]), key=lambda n: [int(z) for z in n.split(".")])) + r"(?!\d)"])
    dm = r.choice([("bbc.co.uk", "github.com"), ("python.org", "mozilla.org"), ("apple.com", "microsoft.com"), ("netflix.com", "spotify.com")]); reg = lambda d: next(e["eventDate"] for e in get(f"https://rdap.org/domain/{d}")["events"] if e["eventAction"] == "registration"); add("new: older domain", f"Which domain was registered first: {dm[0]} or {dm[1]}?", lambda: [r"^\W*(the domain )?\W*" + E(min(dm, key=reg)) + r"|" + E(min(dm, key=reg)) + r"\W* (was|is|came|first|registered)"])
    return Q
def unseen2(seed):
    """A second set of question kinds that nothing was prepared for, for the last exam."""
    r = random.Random(seed + 4242); k = kev(); Q = []; add = lambda kind, q, want: Q.append((kind, q, want)); MN = "January February March April May June July August September October November December".split()
    y = r.choice([2022, 2023, 2024, 2025]); m = collections.Counter(x["dateAdded"][:7] for x in k if x["dateAdded"].startswith(str(y))); add("new: busiest month", f"In which month of {y} were the most vulnerabilities added to the CISA known exploited list?", lambda: ["|".join(MN[int(a[5:]) - 1] for a, n in m.items() if n == max(m.values()))])
    c = r.choice(k)["cveID"]; add("new: EPSS percentile", f"What is the EPSS percentile of {c}? Give a whole percentage.", lambda: (lambda p: [num(int(p + 0.5)) + "|" + num(int(p))])(100 * float(get("https://api.first.org/data/v1/epss?cve=" + c)["data"][0]["percentile"])))
    a, b = r.choice([("3.11", "3.12"), ("3.12", "3.13"), ("3.10", "3.11"), ("3.13", "3.14")])
    def gap(): e = {x["name"]: x["eolFrom"] for x in get("https://endoflife.date/api/v1/products/python/")["result"]["releases"]}; return [num((dt.date.fromisoformat(e[b]) - dt.date.fromisoformat(e[a])).days)]
    add("new: date gap", f"How many days after the end of life of Python {a} is the end of life of Python {b}?", gap)
    p = r.choice(["Chromium V8", "Windows", "Multiple Products", "ColdFusion", "Exchange Server", "Kernel"]); add("new: product count", f"How many entries on the CISA known exploited list have exactly '{p}' as the product?", lambda: [num(sum(x["product"].strip() == p for x in k))])
    return Q
def watts():
    """Whole-laptop power on a Mac, graphics card power on a PC with NVIDIA."""
    try:
        if sys.platform == "darwin":
            o = subprocess.run(["ioreg", "-rw0", "-c", "AppleSmartBattery"], capture_output=True, text=True).stdout; v = [int(x) for x in re.findall(r'"(?:SystemLoad|SystemPowerIn)"=(\d+)', o)]; return max(v) / 1000 if v and max(v) else None
        return float(subprocess.run(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, **({"creationflags": 0x08000000} if WIN else {})).stdout.split()[0])
    except (OSError, ValueError, IndexError): return None
def ask(p, q):
    stop = threading.Event(); W = []
    def meter():
        while not stop.wait(1.0):
            w = watts()
            if w: W.append(w)
    threading.Thread(target=meter, daemon=True).start()
    L = os.path.join(HOME, "profiles", p, "logs", "agent.log"); p0 = os.path.getsize(L) if os.path.exists(L) else 0; t = time.time()
    try: o = subprocess.run([HERMES, "-p", p, "-z", q + " Answer in one or two lines."], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, stdin=subprocess.DEVNULL).stdout
    except subprocess.TimeoutExpired: o = "TIMEOUT"
    s = time.time() - t; stop.set(); f = open(L, encoding="utf-8", errors="replace"); f.seek(p0); g = f.read(); C = re.findall(r"API call #\d+: model=(\S+).*? in=(\d+) out=(\d+) total=\d+ latency=([\d.]+)s(?: cache=(\d+)/)?", g)
    return o.strip(), dict(sec=round(s, 1), calls=len(C), read=sum(int(x[1]) for x in C), new=sum(int(x[1]) - int(x[4] or 0) for x in C), wrote=sum(int(x[2]) for x in C), model_sec=round(sum(float(x[3]) for x in C), 1), watts=round(sum(W) / len(W), 1) if W else None, models=sorted({x[0] for x in C}), codemode=bool(re.search(r"tool codemode|codemode", g)))
def main():
    seeds = [int(x) for x in sys.argv[1].split(",")]; P = sys.argv[2:]; out = os.environ.get("OUT", "compare.jsonl"); R = collections.defaultdict(list)
    for p in P:   # one setup at a time, so each keeps its own prompt cache
        for s in seeds:
            for kind, q, want in questions(s) + (unseen(s) if s >= 100 else []) + (unseen2(s) if s >= 200 else []):
                try: w = want()
                except Exception as e: print("skipped, source failed:", kind, type(e).__name__, flush=True); continue
                a, m = ask(p, q); dropped = not a and not m["calls"]
                if dropped: time.sleep(5); a, m = ask(p, q)   # Hermes lost the request before any model saw it
                hit = lambda w: all(re.search(x, a, re.I) for x in w); ok = hit(w)
                if not ok and kind in ("GitHub commits", "exchange rate"): _c.clear(); ok = hit(want())   # it may have changed while the agent worked
                rec = dict(profile=p, seed=s, kind=kind, ok=ok, dropped=dropped, q=q, want=w, answer=a[-600:], **m); R[p].append(rec); open(out, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
                if not ok: print(f"  BAD {p} {s} [{kind}] {m['sec']}s {'codemode' if m['codemode'] else ''} want {[x[:40] for x in w]} got {a[-170:]!r}", flush=True)
        x = R[p]; n = len(x) or 1; print(f"== {p}: {sum(r['ok'] for r in x)}/{n} right, {sum(r['sec'] for r in x) / n:.1f}s each", flush=True)
    med = lambda x: sorted(x)[len(x) // 2]
    for p in P:
        x = R[p]; n = len(x); print(f"{p}: {sum(r['ok'] for r in x)}/{n} right | {sum(r['sec'] for r in x) / n:.1f}s average, {med([r['sec'] for r in x])}s typical, {max(r['sec'] for r in x)}s worst | {sum(r['calls'] for r in x) / n:.1f} model calls | read {sum(r['read'] for r in x) // n} tokens ({sum(r['new'] for r in x) // n} new) | wrote {sum(r['wrote'] for r in x) // n} | {sum(r['wrote'] for r in x) / max(1, sum(r['model_sec'] for r in x)):.0f} tokens/s | {sum((r['watts'] or 0) for r in x) / n:.0f} W | used codemode {sum(r['codemode'] for r in x)} | {collections.Counter(m for r in x for m in r['models'])}")
    print("ALLDONE", flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "truth":
        for kind, q, w in questions(int(sys.argv[2])) + (unseen(int(sys.argv[2])) if int(sys.argv[2]) >= 100 else []) + (unseen2(int(sys.argv[2])) if int(sys.argv[2]) >= 200 else []):
            try: print(kind, "|", q, "|", w())
            except Exception as e: print("FAIL", kind, type(e).__name__, e)
    else: main()
