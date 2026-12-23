"""Extra read-only calls for codemode. Every file in this folder is loaded at start; CALLS maps a name to
(function, inputs, required inputs, what it returns, what it is for, example). http() and gh() are provided by codemode."""
import base64, ipaddress, os, platform, re, shutil, subprocess, urllib.parse as up, urllib.request as ur, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
q = lambda s: up.quote(str(s), safe="")
def host(s):
    s = str(s).strip().lower(); s = up.urlsplit(s).hostname if "://" in s else s.split("/")[0]
    if not s or not re.fullmatch(r"[a-z0-9.-]{3,253}", s) or "." not in s: raise ValueError("give a domain name such as example.com")
    return s
def pubip(s):
    try: a = ipaddress.ip_address(str(s).strip())
    except ValueError: raise ValueError("give an IP address such as 1.1.1.1")
    if not a.is_global: raise ValueError(f"{a} is a private address; only public ones can be looked up")
    return str(a)
def missing(f, msg):
    try: return f()
    except ValueError as e:
        if "HTTP 404" in str(e): raise ValueError(msg)
        raise
# --- threat and network facts
def rdap(kind, x):
    """Registration record straight from the registry that holds it; rdap.org is the backup because it limits busy users."""
    if kind == "ip": urls = [f"https://rdap.arin.net/registry/ip/{x}", f"https://rdap.org/ip/{x}"]
    else:
        tld = x.rsplit(".", 1)[-1]; s = next((u[0] for t, u in http("https://data.iana.org/rdap/dns.json", cache=7 * 86400)["services"] if tld in t), None); urls = ([s.rstrip("/") + f"/domain/{x}"] if s else []) + [f"https://rdap.org/domain/{x}"]
    for u in urls:
        try: return http(u, cache=86400, tries=2)
        except ValueError as e: err = e
    raise err
def org(r):
    """Name of the holder, from the record or any contact inside it"""
    for want in ("registrant", "administrative", "abuse"):
        for e in r.get("entities", []):
            if want in e.get("roles", []):
                n = next((v[3] for v in e.get("vcardArray", [0, []])[1] if v[0] == "fn"), None)
                if n: return n
    return None
def ip_info(a):
    ip = pubip(a["ip"])
    try: s = http(f"https://internetdb.shodan.io/{ip}")
    except ValueError as e:
        if "404" not in str(e): raise
        s = {}
    r = rdap("ip", ip)
    return dict(ip=ip, owner=org(r) or r.get("name"), network=r.get("name"), country=r.get("country"), range=f"{r.get('startAddress')} - {r.get('endAddress')}", open_ports=s.get("ports", []), hostnames=s.get("hostnames", []), tags=s.get("tags", []), known_vulnerabilities=s.get("vulns", []), software=s.get("cpes", []))
def domain_info(a):
    d = host(a["domain"]); base = d
    for i in range(3):
        try: r = rdap("domain", base); break
        except ValueError as e:
            if not re.search(r"HTTP 40[04]", str(e)): raise ValueError(f"the registration service did not answer for {d}; try again")
            if base.count(".") < 2: raise ValueError(f"no registration record for {d}")
            base = base.split(".", 1)[1]
    ev = {e["eventAction"]: e["eventDate"][:10] for e in r.get("events", []) if e.get("eventDate")}
    reg = next((next((v[3] for v in e.get("vcardArray", [0, []])[1] if v[0] == "fn"), None) for e in r.get("entities", []) if "registrar" in e.get("roles", [])), None)
    return dict(domain=d, registered_name=base, registered=ev.get("registration"), expires=ev.get("expiration"), changed=ev.get("last changed"), registrar=reg, nameservers=[n["ldhName"].lower() for n in r.get("nameservers", [])], status=r.get("status", []))
def dns(a):
    t = str(a.get("type") or "A").upper()
    if t not in ("A", "AAAA", "MX", "TXT", "NS", "CNAME", "CAA", "SOA", "DS", "HTTPS"): raise ValueError("type must be A, AAAA, MX, TXT, NS, CNAME, CAA, SOA, DS or HTTPS")
    n = str(a["name"]).strip().lower().rstrip(".")
    if not re.fullmatch(r"[a-z0-9_.-]{3,253}", n): raise ValueError("give a name such as example.com")
    d = http(f"https://cloudflare-dns.com/dns-query?name={q(n)}&type={t}", headers={"Accept": "application/dns-json"}, cache=300)
    return dict(name=n, type=t, exists=d["Status"] != 3, answers=[x["data"].strip('"') for x in d.get("Answer", [])], dnssec=bool(d.get("AD")))
_attack = {}
def attack(a):
    if not _attack:
        d = http("https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json", cache=7 * 86400)
        name = {x["id"]: f"{x['external_references'][0]['external_id']} {x['name']}" for x in d["objects"] if x["type"] == "attack-pattern"}; moved = {x["source_ref"]: name.get(x["target_ref"]) for x in d["objects"] if x["type"] == "relationship" and x.get("relationship_type") == "revoked-by"}
        _attack["t"] = [dict(retired=bool(x.get("revoked") or x.get("x_mitre_deprecated")), replaced_by=moved.get(x["id"]), id=x["external_references"][0]["external_id"], name=x["name"], tactics=[k["phase_name"] for k in x.get("kill_chain_phases", [])], platforms=x.get("x_mitre_platforms", []), about=re.sub(r"\(Citation:[^)]*\)|\[([^\]]*)\]\([^)]*\)", r"\1", x.get("description", "")).split("\n")[0][:500], url=x["external_references"][0].get("url")) for x in d["objects"] if x["type"] == "attack-pattern"]
    w = str(a["query"]).lower().split(); lim = int(a.get("limit") or 8)
    s = [(sum(5 * (t["id"].lower() == k) + 3 * (k in t["name"].lower()) + (k in t["about"].lower()) for k in w), t) for t in _attack["t"] if not t["retired"] or t["id"].lower() in w]
    return [t for n, t in sorted((x for x in s if x[0]), key=lambda x: -x[0])[:lim]]
FEEDS = {"cisa": "https://www.cisa.gov/cybersecurity-advisories/all.xml", "ncsc": "https://www.ncsc.gov.uk/api/1/services/v1/all-rss-feed.xml", "bleepingcomputer": "https://www.bleepingcomputer.com/feed/", "thehackernews": "https://feeds.feedburner.com/TheHackersNews", "krebs": "https://krebsonsecurity.com/feed/", "sans": "https://isc.sans.edu/rssfeed_full.xml"}
def feed(a):
    s = str(a["source"]).lower()
    if s not in FEEDS: raise ValueError("source must be one of " + ", ".join(FEEDS))
    x = http(FEEDS[s], raw=True, cache=600)
    if "<!DOCTYPE" in x[:3000] or "<!ENTITY" in x: raise ValueError("feed format not accepted")
    out = []
    for i in ET.fromstring(x.lstrip("\ufeff").encode()).iter("item"):
        g = lambda k: (i.findtext(k) or "").strip()
        try: w = parsedate_to_datetime(g("pubDate")).astimezone(__import__("datetime").timezone.utc).isoformat()[:16] + "Z"
        except (TypeError, ValueError): w = None
        out.append(dict(source=s, title=re.sub(r"\s+", " ", g("title")), when=w, link=g("link"), about=re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&\w+;", " ", g("description"))).strip()[:300]))
    return sorted(out, key=lambda r: r["when"] or "", reverse=True)[:int(a.get("limit") or 30)]
def euvd(a):
    p = {"size": min(int(a.get("limit") or 20), 100)}
    if a.get("keyword"): p["text"] = a["keyword"]
    if a.get("min_score") is not None: p["fromScore"] = a["min_score"]
    if a.get("exploited"): p["exploited"] = "true"
    d = http("https://euvdservices.enisa.europa.eu/api/search?" + up.urlencode(p))
    return dict(total=d.get("total"), items=[dict(id=x["id"], score=x.get("baseScore"), published=x.get("datePublished"), aliases=(x.get("aliases") or "").split(), description=(x.get("description") or "")[:300]) for x in d["items"]])
# --- software facts
def npm(a):
    n = str(a["name"]); d = missing(lambda: http(f"https://registry.npmjs.org/{up.quote(n, safe='@')}", cache=1800), f"no npm package {n}"); v = d["dist-tags"]["latest"]; m = d["versions"][v]
    return dict(name=n, latest=v, released=d["time"].get(v, "")[:10], license=m.get("license"), about=d.get("description"), deprecated=m.get("deprecated"), dependencies=len(m.get("dependencies", {})), weekly_downloads=http(f"https://api.npmjs.org/downloads/point/last-week/{n}")["downloads"], homepage=d.get("homepage"))
def pypi(a):
    n = str(a["name"]); d = missing(lambda: http(f"https://pypi.org/pypi/{q(n)}/json", cache=1800), f"no PyPI package {n}"); i = d["info"]; f = d["urls"]
    return dict(name=i["name"], latest=i["version"], released=f[0]["upload_time"][:10] if f else None, license=i.get("license_expression") or (i.get("license") or "")[:60] or None, about=i["summary"], python=i.get("requires_python"), homepage=(i.get("project_urls") or {}).get("Homepage") or i.get("home_page"))
def eol(a):
    n = str(a["product"]).lower().strip().replace(" ", "-")
    def get(): return http(f"https://endoflife.date/api/v1/products/{q(n)}/", cache=43200)["result"]
    try: r = get()
    except ValueError as e:
        if "404" not in str(e): raise
        names = [x["name"] for x in http("https://endoflife.date/api/v1/products/", cache=86400)["result"] if n.split("-")[0] in x["name"] or any(n in y for y in x["aliases"])]
        raise ValueError(f"no product {n}" + (f"; did you mean {', '.join(names[:8])}?" if names else ""))
    return dict(product=r["label"], versions=[dict(version=x["name"], name=x.get("label"), long_term=bool(x.get("isLts")), extended_until=x.get("eoesFrom"), released=x.get("releaseDate"), supported=not x.get("isEol"), support_ends=x.get("eolFrom"), latest=(x.get("latest") or {}).get("name"), latest_date=(x.get("latest") or {}).get("date")) for x in r["releases"]])
def brew(a):
    n = str(a["name"]).lower(); d = missing(lambda: http(f"https://formulae.brew.sh/api/formula/{q(n)}.json", cache=1800), f"no Homebrew formula {n}"); return dict(name=d["name"], latest=d["versions"]["stable"], about=d["desc"], license=d["license"], homepage=d["homepage"], deprecated=d["deprecated"])
def rp(a):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", str(a["repo"])): raise ValueError("repo must look like owner/name")
    return a["repo"]
def gh_repo(a): x = gh(f"/repos/{rp(a)}"); return dict(repo=x["full_name"], about=x["description"], stars=x["stargazers_count"], language=x["language"], license=(x["license"] or {}).get("spdx_id"), open_issues=x["open_issues_count"], default_branch=x["default_branch"], last_push=x["pushed_at"], archived=x["archived"], visibility=x["visibility"], topics=x["topics"])
def gh_rel(a): return [dict(tag=x["tag_name"], name=x["name"], when=(x["published_at"] or "")[:10], prerelease=x["prerelease"], notes=(x["body"] or "")[:1500], files=[f["name"] for f in x["assets"]][:12]) for x in gh(f"/repos/{rp(a)}/releases", per_page=min(int(a.get("limit") or 5), 50), page=int(a.get("page") or 1))]
def gh_latest(a):
    try: x = gh(f"/repos/{rp(a)}/releases/latest")
    except ValueError as e:
        if "404" in str(e) or "Not Found" in str(e): return None
        raise
    return dict(tag=x["tag_name"], name=x["name"], when=(x["published_at"] or "")[:10], notes=(x["body"] or "")[:1500])
def gh_iss(a): return [dict(number=x["number"], title=x["title"], state=x["state"], labels=[l["name"] for l in x["labels"]], comments=x["comments"], updated=x["updated_at"][:10], url=x["html_url"], text=(x["body"] or "")[:400]) for x in gh("/search/issues", q=f"repo:{rp(a)} is:issue {a.get('query', '')} " + (f"state:{a['state']}" if a.get("state") in ("open", "closed") else ""), per_page=min(int(a.get("limit") or 10), 50))["items"]]
def gh_find(a): return [dict(repo=x["full_name"], about=x["description"], stars=x["stargazers_count"], language=x["language"], last_push=x["pushed_at"][:10], license=(x["license"] or {}).get("spdx_id")) for x in gh("/search/repositories", q=str(a["query"]), sort=a.get("sort"), per_page=min(int(a.get("limit") or 10), 50))["items"]]
def gh_file(a):
    x = gh(f"/repos/{rp(a)}/contents/" + up.quote(str(a["path"]).strip("/")), ref=a.get("branch"))
    if isinstance(x, list): return dict(folder=a["path"], items=[f"{i['name']}{'/' if i['type'] == 'dir' else ''}" for i in x])
    return dict(path=x["path"], size=x["size"], text=base64.b64decode(x["content"]).decode("utf-8", "replace")[:200000])
# --- general
def hn(a): return [dict(title=x["title"], points=x["points"], comments=x["num_comments"], when=x["created_at"][:10], link=x.get("url") or f"https://news.ycombinator.com/item?id={x['objectID']}") for x in http("https://hn.algolia.com/api/v1/" + ("search_by_date" if a.get("newest") else "search") + "?" + up.urlencode({"query": a["query"], "tags": "story", "hitsPerPage": min(int(a.get("limit") or 10), 50)}))["hits"]]
def stack(a):
    import html
    return [dict(title=html.unescape(x["title"]), score=x["score"], answered=x["is_answered"], answers=x["answer_count"], tags=x["tags"], link=x["link"]) for x in http("https://api.stackexchange.com/2.3/search/advanced?" + up.urlencode({"site": a.get("site") or "stackoverflow", "q": a["query"], "order": "desc", "sort": "relevance", "pagesize": min(int(a.get("limit") or 8), 30)}))["items"]]
def wiki(a): d = missing(lambda: http("https://en.wikipedia.org/api/rest_v1/page/summary/" + q(str(a["title"]).replace(" ", "_")), cache=86400), f"no Wikipedia page {a['title']}"); return dict(title=d["title"], text=d["extract"], link=d["content_urls"]["desktop"]["page"])
def weather(a):
    g = http("https://geocoding-api.open-meteo.com/v1/search?" + up.urlencode({"name": a["place"], "count": 1}), cache=86400).get("results")
    if not g: raise ValueError(f"cannot find the place {a['place']}")
    g = g[0]; d = http("https://api.open-meteo.com/v1/forecast?" + up.urlencode({"latitude": g["latitude"], "longitude": g["longitude"], "timezone": "auto", "forecast_days": min(int(a.get("days") or 3), 14), "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_speed_10m_max"}))["daily"]
    return dict(place=f"{g['name']}, {g.get('country', '')}", days=[dict(date=t, max_c=d["temperature_2m_max"][i], min_c=d["temperature_2m_min"][i], rain_chance=d["precipitation_probability_max"][i], rain_mm=d["precipitation_sum"][i], wind_kmh=d["wind_speed_10m_max"][i]) for i, t in enumerate(d["time"])])
def fx(a): d = http("https://api.frankfurter.dev/v1/latest?" + up.urlencode({"base": str(a["base"]).upper(), "symbols": ",".join(a["to"]) if isinstance(a["to"], list) else str(a["to"]).upper()})); return dict(date=d["date"], base=d["base"], rates=d["rates"])
STATUS = {"github": "https://www.githubstatus.com", "cloudflare": "https://www.cloudflarestatus.com", "openai": "https://status.openai.com", "claude": "https://status.claude.com"}
def service(a):
    n = str(a["name"]).lower()
    if n not in STATUS: raise ValueError("name must be one of " + ", ".join(STATUS))
    d = http(STATUS[n] + "/api/v2/summary.json", cache=60); return dict(service=n, state=d["status"]["description"], incidents=[dict(name=i["name"], impact=i["impact"], since=i["created_at"][:16]) for i in d.get("incidents", [])], affected=[c["name"] for c in d["components"] if c["status"] != "operational"][:15])
def machine(a):
    d = shutil.disk_usage(os.path.expanduser("~")); r = dict(machine=platform.node(), system=f"{platform.system()} {platform.release()}", cpus=os.cpu_count(), disk_free_gb=round(d.free / 1e9), disk_total_gb=round(d.total / 1e9))
    run = lambda *c: subprocess.run(c, capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL, **({"creationflags": 0x08000000} if os.name == "nt" else {})).stdout
    try:
        if os.name == "nt":
            import ctypes
            class M(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("tot", "av", "a", "b", "c", "d", "e")]
            m = M(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); r.update(memory_total_gb=round(m.tot / 1e9, 1), memory_free_gb=round(m.av / 1e9, 1))
        elif platform.system() == "Darwin": r.update(memory_total_gb=round(int(run("sysctl", "-n", "hw.memsize")) / 1e9, 1), memory_free_percent=int(re.search(r"free percentage: (\d+)", run("memory_pressure"))[1]))
        if shutil.which("nvidia-smi"): g = run("nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits").strip().split(", "); r["gpu"] = dict(name=g[0], used_mb=int(g[1]), total_mb=int(g[2]), busy_percent=int(g[3]))
    except (OSError, ValueError, TypeError, IndexError, subprocess.TimeoutExpired): pass
    return r
def models(a):
    out = []
    for m in CONFIG["models"]:
        try:
            with ur.urlopen(m["url"].rstrip("/") + "/models", timeout=5) as r: ok = r.status == 200
        except OSError: ok = False
        out.append(dict(model=m["model"], url=m["url"], answering=ok))
    return out
A = "await api."
CALLS = {
 "net.ip": (ip_info, "{ip}", ["ip"], "{ip, owner, network, country, range, open_ports, hostnames, tags, known_vulnerabilities, software}", "who owns a public IP address, open ports and known vulnerabilities seen from the internet", "return await api.net.ip({ip:'1.1.1.1'});"),
 "net.domain": (domain_info, "{domain}", ["domain"], "{domain, registered, expires, changed, registrar, nameservers, status}", "domain registration (whois): age, expiry, registrar", "return await api.net.domain({domain:'example.com'});"),
 "net.dns": (dns, "{name, type?: 'A'|'AAAA'|'MX'|'TXT'|'NS'|'CNAME'|'CAA'|...}", ["name"], "{name, type, exists, answers:[text], dnssec}", "DNS lookup of a domain, mail records, SPF, DMARC", "return await api.net.dns({name:'_dmarc.example.com', type:'TXT'});"),
 "attack.search": (attack, "{query, limit?}", ["query"], "[{id:'T1566', name, retired, replaced_by, tactics, platforms, about, url}]", "MITRE ATT&CK techniques by words or id", "return await api.attack.search({query:'phishing', limit:3});"),
 "news.feed": (feed, "{source: 'cisa'|'ncsc'|'bleepingcomputer'|'thehackernews'|'krebs'|'sans', limit?}", ["source"], "[{source, title, when, link, about}] newest first", "latest security news and advisories from one source", "return await api.news.feed({source:'cisa', limit:5});"),
 "euvd.search": (euvd, "{keyword?, min_score?, exploited?: bool, limit?}", [], "{total, items:[{id, score, published, aliases, description}]}", "European Union vulnerability database", "return await api.euvd.search({keyword:'cisco', min_score:9, limit:5});"),
 "npm.package": (npm, "{name}", ["name"], "{latest, released, license, about, deprecated, dependencies, weekly_downloads, homepage}", "newest version and facts of an npm (JavaScript) package", "return await api.npm.package({name:'react'});"),
 "pypi.package": (pypi, "{name}", ["name"], "{latest, released, license, about, python, homepage}", "newest version and facts of a PyPI (Python) package", "return await api.pypi.package({name:'requests'});"),
 "brew.formula": (brew, "{name}", ["name"], "{latest, about, license, homepage, deprecated}", "newest version of a Homebrew (Mac) formula", "return await api.brew.formula({name:'ffmpeg'});"),
 "eol.product": (eol, "{product: 'python'|'windows-server'|'ubuntu'|'nodejs'|...}", ["product"], "{product, versions:[{version, name, long_term, released, supported, extended_until, support_ends, latest, latest_date}]}", "end of life: which versions of a product are still supported", "return (await api.eol.product({product:'python'})).versions.filter(v => v.supported);"),
 "github.repo": (gh_repo, "{repo:'owner/name'}", ["repo"], "{about, stars, language, license, open_issues, default_branch, last_push, archived, visibility, topics}", "facts of a GitHub repository, including private or public", "return await api.github.repo({repo:'denoland/deno'});"),
 "github.releases": (gh_rel, "{repo, limit? (max 50), page?}", ["repo"], "[{tag, name, when, prerelease, notes, files}] newest first", "releases and release notes of a GitHub project", "return (await api.github.releases({repo:'denoland/deno', limit:1}))[0].tag;"),
 "github.latest_release": (gh_latest, "{repo}", ["repo"], "{tag, name, when, notes} or null", "the release GitHub marks as latest (stable)", "return (await api.github.latest_release({repo:'denoland/deno'})).tag;"),
 "github.issues": (gh_iss, "{repo, query?, state?: 'open'|'closed', limit?}", ["repo"], "[{number, title, state, labels, comments, updated, url, text}]", "search the issues of a GitHub project, for example an error message", "return await api.github.issues({repo:'denoland/deno', query:'permission', limit:5});"),
 "github.find": (gh_find, "{query, sort?: 'stars'|'updated', limit?}", ["query"], "[{repo, about, stars, language, last_push, license}]", "find GitHub projects by words", "return await api.github.find({query:'kanban language:swift', sort:'stars', limit:5});"),
 "github.file": (gh_file, "{repo, path, branch?}", ["repo", "path"], "{path, size, text} or {folder, items}", "read one file or list a folder of a GitHub repository", "return (await api.github.file({repo:'denoland/deno', path:'README.md'})).text.slice(0, 500);"),
 "stack.search": (stack, "{query, site?, limit?}", ["query"], "[{title, score, answered, answers, tags, link}]", "find Stack Overflow questions about a programming problem or error", "return await api.stack.search({query:'swiftui table column width'});"),
 "hn.search": (hn, "{query, newest?: bool, limit?}", ["query"], "[{title, points, comments, when, link}]", "what developers discuss on Hacker News; popular topics", "return await api.hn.search({query:'local ai', newest:true, limit:5});"),
 "wiki.summary": (wiki, "{title}", ["title"], "{title, text, link}", "short explanation of a subject from Wikipedia", "return await api.wiki.summary({title:'Kanban'});"),
 "weather.forecast": (weather, "{place, days? (max 14)}", ["place"], "{place, days:[{date, max_c, min_c, rain_chance, rain_mm, wind_kmh}]}", "weather forecast for a town", "return await api.weather.forecast({place:'Paris', days:3});"),
 "money.rates": (fx, "{base:'GBP', to:['USD','EUR']}", ["base", "to"], "{date, base, rates}", "currency exchange rates", "return await api.money.rates({base:'GBP', to:['USD']});"),
 "service.status": (service, "{name: 'github'|'cloudflare'|'openai'|'claude'}", ["name"], "{service, state, incidents, affected}", "is a big online service down right now", "return await api.service.status({name:'github'});"),
 "local.machine": (machine, "{}", [], "{machine, system, cpus, disk_free_gb, memory..., gpu}", "disk, memory and graphics card of this computer", "return await api.local.machine({});"),
 "local.models": (models, "{}", [], "[{model, url, answering}]", "which local AI models are running", "return await api.local.models({});"),
}
