"""Answer simple fact questions in code. route(text) recognises the question, pulls out the details and names the script to run,
or returns None when anything in the question is not understood. Being unsure is fine: the model then uses the tool itself."""
import calendar, datetime as dt, ipaddress, re
NUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}; NUM.update(a=1, an=1, couple=2, fourteen=14, thirty=30, sixty=60, ninety=90)
MON = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}; UNIT = {"day": 1, "week": 7, "fortnight": 14, "month": 30, "quarter": 90, "year": 365}
DO = r"(?:write|create|make|build|fix|implement|refactor|e-?mail|draft|summari[sz]e|save|add|change|rename|delete|remove|update|generate|run|test|review|translate|compare)"
WORK = re.compile(r"(?:^|[.!?;]\s+|\b(?:please|can you|could you|then|and|to me,?|i want you to|i need you to|help me(?: to)?)\s+)" + DO + r"\b(?! it, and)|\b(?:explain|why|script|function|refactor|parser|how (?:do|can|should|would) (?:i|we|you))\b", re.I)
CUR = {"pound": "GBP", "pounds": "GBP", "sterling": "GBP", "dollar": "USD", "dollars": "USD", "euro": "EUR", "euros": "EUR", "yen": "JPY"}; CODES = set("GBP USD EUR JPY AUD CAD CHF CNY SEK NOK DKK PLN INR NZD CZK HUF TRY ZAR BRL MXN SGD HKD KRW".split())
COMMON = set("""a an the of on in to for from by with at and or is are was were be been has have had do does did it its it's that this these those there which what who when how many much me tell give please can you i want know show currently now right so far ever all time one them their any some about according according whats what's cisa cisa's known exploited exploit list catalog catalogue kev""".split())
KEV_WORDS = COMMON | set("""vulnerabilities vulnerability vulns entries entry cves cve bugs flaws weaknesses added add adds put joined new security total overall vendor vendors company companies maker makers most top number count tied linked connected ransomware epss score scores higher above over least more than highest chance likely exploited percentage percent round rounded whole nearest different distinct unique appear appears come listed due next within days during winner between""".split())
CVE_WORDS = COMMON | set("""cvss base score scores severity rating nvd date added due fix fixed patch by being actively exploited vulnerability bug product products vendor affect affects affected epss chance likely highest lowest first most rank order compare days between number says say added add serious bad critical high risk""".split())
def leftover(t, allowed):
    """Words this code does not understand. Any at all means the question may ask for something else, so the model takes it."""
    return [w for w in re.findall(r"[a-z][a-z'-]*", t) if w not in allowed and w.rstrip("s") not in allowed]
def period(t):
    """(settings, text without the period); settings is {} when there is no period, None when it is unclear"""
    m = re.search(r"\b(?:in|over|during|within)?\s*(?:the\s+)?(?:last|past|previous)\s+(?:(\d+|[a-z]+)\s+)?(day|week|fortnight|month|quarter|year)s?\b", t)
    if m:
        n = 1 if m[1] is None else int(m[1]) if m[1].isdigit() else NUM.get(m[1])
        return ({"days": n * UNIT[m[2]]} if n else None), t.replace(m[0], " ")
    m = re.search(r"\b(?:in|during|for|from)\s+(?:(" + "|".join(MON) + r")\s+)?(20[12]\d)\b", t)
    if m and m[1]: y, k = int(m[2]), MON[m[1]]; return {"from": f"{y}-{k:02d}-01", "to": f"{y}-{k:02d}-{calendar.monthrange(y, k)[1]}"}, t.replace(m[0], " ")
    if m: return {"year": int(m[2])}, t.replace(m[0], " ")
    if re.search(r"\btoday\b", t): return {"days": 1}, t.replace("today", " ")
    if re.search(r"\bthis (week|month|year)\b", t): d = dt.date.today(); w = re.search(r"\bthis (week|month|year)\b", t)[1]; return {"from": (d - dt.timedelta(days=d.weekday()) if w == "week" else d.replace(day=1) if w == "month" else d.replace(month=1, day=1)).isoformat()}, re.sub(r"\bthis (week|month|year)\b", " ", t)
    return {}, t
def route(q, vendors=lambda: [], products=lambda: {}):
    q = re.sub(r"\s*Answer in one[^.]*\.|\s*One sentence\.|\s*Give (the number for the winner|2 decimals)\.", "", q).strip(); t = q.lower()
    if len(q) > 320 or WORK.search(q) or "```" in q: return None
    cves = list(dict.fromkeys(c.upper() for c in re.findall(r"cve-\d{4}-\d{4,7}", t))); repo = re.search(r"(?<![\w/.@-])([A-Za-z0-9][\w-]{0,38}/[\w.-]{1,60}\w)(?![\w/])", re.sub(r"https?://(www\.)?github\.com/", "", q))
    if cves:
        if leftover(re.sub(r"cve-\d{4}-\d{4,7}", " ", t), CVE_WORDS): return None
        if len(cves) == 1 and re.search(r"how (many days|long)\b.*\bbetween\b.*\b(added|kev|list)\b.*\bdue\b", t): return "cve-brief", {"cves": cves}
        if len(cves) > 20 or re.search(r"\b(between|difference|days? (after|before)|average|how (long|many days)|patch|mitigat|affected versions?|exploit code|poc)\b", t): return None
        if len(cves) > 1 and re.search(r"epss|likely|chance|rank|prioriti", t): return "epss-compare", {"cves": cves}
        if re.search(r"cvss|score|severity|exploited|\bkev\b|cisa|epss|product|vendor|what is|date|due", t): return "cve-brief", {"cves": cves}
        return None
    if re.search(r"known[- ]exploited|\bkev\b", t):
        s, rest = period(t)
        if s is None or re.search(r"\b(between|before|after|since|until|average|mean|median|share|ratio|proportion|except|excluding|without|not|per|each month|trend|cvss|critical|severity|first|oldest|newest|latest|only one|exactly|fewer|less|least|overdue|sort|list all|name them)\b", rest): return None
        if re.search(r"\bdue\b", rest):
            m = re.search(r"due (?:in|within) (?:the )?(?:next )?(\d+) days", rest)
            if not m: return None
            s["due_within_days"] = int(m[1])
        if re.search(r"percent|%", rest) and not ("ransomware" in rest and "epss" not in rest): return None
        if re.search(r"distinct|different|unique", rest) and not re.search(r"(distinct|different|unique) (vendors|companies|makers)", rest): return None
        found = []
        for v in sorted(vendors(), key=len, reverse=True):
            m = re.search(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", q)
            if m and v not in ("CISA",) and not any(a <= m.start() < b for a, b, _ in found): found.append((m.start(), m.end(), v))
        found = [v for _, _, v in sorted(found)]
        slot = re.search(r"\b(?:how many|number of|total)\s+([\w.-]+(?:\s[\w.-]+)?)\s+(?:vulnerabilities|entries|cves|bugs|flaws)\b", rest); plain = {"known", "exploited", "new", "security", "cisa", "kev", "of", "the", "different", "total", "actively"}
        if slot and not found and not set(slot[1].split()) <= plain:
            v = next((v for v in vendors() if v.lower() == slot[1]), None)
            if not v: return None   # a vendor we do not recognise
            found = [v]
        if found: s["vendors"] = found
        clean = rest
        for v in found: clean = clean.replace(v.lower(), " ")
        if leftover(re.sub(r"\d+(st|nd|rd|th)?", " ", clean), KEV_WORDS): return None
        if "epss" in rest or "exploit chance" in rest:
            m = re.search(r"(?:epss|chance)[^.\d]{0,40}?(?:of|above|over|at least|than|>=?)\s*(0?\.\d+|\d+ ?%)", rest)
            if m: s["min_epss"] = float(m[1].strip("% ")) / (100 if "%" in m[1] else 1)
            elif not re.search(r"highest|most likely|top", rest): return None
        return ("kev-query", s) if s or re.search(r"how many|total|most|number|percent|%", t) else None
    m = re.search(r"\bT\d{4}(?:\.\d{3})?\b", q)
    if m and re.search(r"mitre|att&?ck|techni|tactic|what is", t): return "attack-technique", {"query": m[0]}
    m = re.search(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])", q)
    if m and all(int(x) < 256 for x in m[1].split(".")) and ipaddress.ip_address(m[1]).is_global and len(re.findall(r"\d+(?:\.\d+){3}", q)) == 1 and re.search(r"\b(who|owns?|owner|belongs?|ports?|reputation|look ?up|check|ip address)\b", t): return "ip-check", {"ip": m[1]}
    if re.search(r"exchange rate|convert|\b(in|to|into)\b.*\b(rate|central bank|worth)\b|how (much|many) .*\b(pounds?|dollars?|euros?|yen|gbp|usd|eur|jpy)\b", t):
        c = [CUR.get(w.lower()) or w for w in re.findall(r"\b[A-Za-z]+\b", q) if w.lower() in CUR or w in CODES]; c = list(dict.fromkeys(c)); a = re.search(r"(\d+(?:[.,]\d+)*)", q)
        if len(c) >= 2:
            if re.match(r"how many", t) and not re.search(r"how many .* (is|are) ", t): return None
            if re.match(r"how many .* (is|are) ", t): c = c[1:] + c[:1]
            return "exchange-rate", {"base": c[0], "to": c[1:], "amount": float(a[1].replace(",", "")) if a else 1}
    if re.search(r"\b(npm|pypi|osv|package|packages|package\.json|requirements\.txt|dependenc)", t) and re.search(r"vulnerab|cve|secur|safe|audit", t):
        eco = "PyPI" if re.search(r"pypi|python|requirements\.txt|\bpip\b", t) else "npm" if re.search(r"npm|package\.json|javascript|node", t) else None
        p = {n: v for n, v in re.findall(r"(@?[A-Za-z][\w./-]*)\s*(?:@|==|\s)(?:version\s+|v)?(\d+(?:\.\d+)+[\w.-]*\w|\d+\.\d+)", re.sub(r"\b(version|package|the|npm|pypi)\b\s*(?=v?\d)", "", q, flags=re.I)) if n.lower() not in ("version", "package", "has", "and", "pypi", "npm", "using", "osv")}
        if eco and p: return ("package-check", {"name": next(iter(p)), "ecosystem": eco, "version": next(iter(p.values()))}) if len(p) == 1 else ("dependency-audit", {"ecosystem": eco, "packages": p})
        return None
    if repo and "." not in repo[1].split("/")[0] and re.search(r"github|repo|commit|release", t):
        r = repo[1]
        if re.search(r"how many releases", t):
            s, rest = period(t); return ("github-releases", {"repo": r, **s}) if s is not None and set(s) <= {"year"} and not re.search(r"\b(stable|pre-?release|major|minor|patch|average|between|since|before|after)\b", rest) else None
        if re.search(r"\b(between|how many (commits|releases)|contributors?|issues?|average|since|author)\b", t): return None
        if re.search(r"commit|hash", t): m = re.search(r"(?:latest|last|newest|recent)\s+(\d+|[a-z]+)?\s*(?:short )?(?:commit|hash)", t); n = 1 if not m or not m[1] else int(m[1]) if m[1].isdigit() else NUM.get(m[1], 5); return "github-latest", {"repo": r, "limit": min(max(n, 1), 30)}
        if re.search(r"pull request|build|\bci\b|health", t): return "repo-health", {"repo": r}
        if re.search(r"release|version|licen[sc]e|stars?\b|language|what is|archived", t): return "github-facts", {"repo": r}
        return None
    m = re.search(r"which of (?:these|the following) (npm|pypi) packages\b.*\b(?:most recently|newest|latest)\b[^:]*:\s*(.+?)\??$", q, re.I)
    if m: n = [x.strip() for x in re.split(r",|\bor\b|\band\b", m[2]) if x.strip()]; return ("latest-version", {"names": n, "source": m[1].lower()}) if 2 <= len(n) <= 8 and all(re.fullmatch(r"@?[\w./-]+", x) for x in n) and re.search(r"released|version|updated", t) else None
    if re.search(r"\b(version|release)\b", t) and re.search(r"latest|newest|current|right now|install", t):
        src = "npm" if "npm" in t else "pypi" if re.search(r"pypi|\bpip\b", t) else "brew" if re.search(r"homebrew|\bbrew\b", t) else None
        m = re.search(r"npm package ([@\w./-]+\w)|pypi package ([\w.-]+\w)|(?:version|release) of (?:the )?(?:npm |pypi |python |homebrew )?(?:package |formula )?([@\w./-]+\w)|latest ([\w.-]+) version", q, re.I)
        n = next((x for x in m.groups() if x), None) if m else None
        if src and n and n.lower() not in ("the", "npm", "pypi", "package") and not re.search(r"\band\b|,", t.split(n.lower(), 1)[1][:12]): return "latest-version", {"names": [n], "source": src}
        return None
    if re.search(r"\bsupported\b|support (?:for|end)|supports? .{0,25}\bends?\b|(?:end|out)[- ]of[- ](?:life|support)|\beol\b", t) and not re.search(r"\b(newest|how many|longest)\b", t):
        if re.search(r"\boldest\b.*\bsupported\b|\bwhich versions?\b.*\bsupported\b", t):
            for name in sorted(products(), key=len, reverse=True):
                if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", t) and len(name) > 1: return "support-check", {"product": products()[name]}
            return None
        for name in sorted(products(), key=len, reverse=True):
            m = re.search(r"(?<![\w-])" + re.escape(name) + r"(?:\s+version)?\s+v?(\d+(?:\.\d+)*)(?![\w.]*\d)", t)
            if m: return "support-check", {"product": products()[name], "version": m[1]}
        return None
    D = list(dict.fromkeys(re.findall(r"(?<![\w@/.-])((?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,24})(?![\w/-])", t)))
    if 2 <= len(D) <= 6 and re.search(r"registered first|\bolder\b|\boldest\b", t) and "domain" in t: return "domain-compare", {"domains": D}
    m = re.search(r"(?<![\w@/.-])((?:[a-z0-9][a-z0-9-]*\.)+(?:[a-z]{2,24}))(?![\w/-])", t)
    if m and len(set(re.findall(r"(?<![\w@/.-])(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,24}(?![\w/-])", t))) == 1 and re.search(r"\b(dmarc|spf|regist\w+|whois|registrar|expir\w+|mail (server|protection)|email protection|nameservers?|domain)\b", t): return "domain-check", {"domain": m[1]}
    if re.search(r"\b(weather|forecast|rain|temperature)\b", t):
        m = re.search(r"\b(?:in|for|at)\s+([A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)*)", q); s, _ = period(t); n = re.search(r"next (\d+) days", t)
        return ("weather", {"place": m[1], "days": int(n[1]) if n else 3}) if m and not s and m[1].lower() not in MON else None
    n = [x for x in ("github", "cloudflare", "openai", "claude") if re.search(rf"\b{x}\b", t)]
    if n and re.search(r"\b(down|outage|up right now|having (any )?(problems|issues)|status|incident)\b", t): return "service-status", {"names": n}
    if re.search(r"security (news|headlines)|cyber ?security headlines|(news|headlines).*(cyber|security)|(cyber|security).*(news|headlines)", t) and "about" not in t: s, _ = period(t); return ("security-news", {"days": s.get("days", 2), "limit": 10}) if s is not None else None
    if re.search(r"\b(threat brief|daily brief|morning brief|threat digest)\b", t): return "threat-brief", {"days": 1}
    if re.search(r"\b(kanban|the board|task board)\b", t) and re.search(r"\b(status|running|blocked|how many|what is|state|progress)\b", t): return "board-summary", {}
    return None
def facts(s):
    """Numbers, dates, ids and versions in a text, written one way so they can be compared."""
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s); out = set()
    for d, m, y in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]{3,9})\.?,?\s+((?:19|20)\d\d)\b", s): out |= {f"{y}-{k:02d}-{int(d):02d}" for n, k in MON.items() if m.lower()[:3] == n[:3]}
    for m, d, y in re.findall(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+((?:19|20)\d\d)\b", s): out |= {f"{y}-{k:02d}-{int(d):02d}" for n, k in MON.items() if m.lower()[:3] == n[:3]}
    s = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?[A-Z][a-z]{2,8}\.?,?\s+(?:19|20)\d\d\b|\b[A-Z][a-z]{2,8}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+(?:19|20)\d\d\b", " ", s)
    out |= {x.lower().rstrip(".") for x in re.findall(r"CVE-\d+-\d+|T\d{4}(?:\.\d{3})?|\b\d{4}-\d\d-\d\d\b|\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,10}\b|\d+(?:\.\d+)+|\d+", s)}
    out |= {f"{y}-{k:02d}" for m, y in re.findall(r"\b([A-Za-z]{3,9})\.?,?\s+((?:19|20)\d\d)\b", s) for n, k in MON.items() if m.lower()[:3] == n[:3] and m.lower() in (n, n[:3], n[:4])}
    return {re.sub(r"^(\d+)\.0+$", r"\1", x) for x in out}
def agrees(reply, answer, question, data=""):
    """True when every figure in the reply comes from the data or the question, and the reply uses the data at all."""
    r, a, q = facts(reply), facts(answer), facts(question); a |= {x[:7] for x in a if re.fullmatch(r"\d{4}-\d\d-\d\d", x)}; allowed = a | q | facts(data) | {str(int(x[8:])) for x in a if re.fullmatch(r"\d{4}-\d\d-\d\d", x)} | {x[:4] for x in a if re.fullmatch(r"\d{4}-\d\d-\d\d", x)}
    r = {x for x in r if not (len(x) == 1 and x.isdigit() and x not in a) or x in allowed} if len(r) > 1 else r
    rounded = lambda x: any(re.fullmatch(r"\d+(\.\d+)?", y) and re.fullmatch(r"\d+(\.\d+)?", x) and abs(float(x) - float(y)) <= 0.5 * 10 ** -(len(x.split(".")[1]) if "." in x else 0) and "." in y for y in a) or any(re.fullmatch(r"\d+(\.\d+)?", x) and re.fullmatch(r"0?\.\d+", y) and abs(float(x) - 100 * float(y)) < 0.51 for y in a)
    if any(x not in allowed and not rounded(x) for x in r): return False
    new = a - q
    return not new or bool(r & new) or any(rounded(x) for x in r) or bool(set(re.findall(r"[a-z]{5,}", reply.lower())) & (set(re.findall(r"[a-z]{5,}", answer.lower())) - set(re.findall(r"[a-z]{5,}", question.lower()))))
