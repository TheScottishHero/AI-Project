"""Questions about your own code, answered from a CodeGraph map (https://github.com/colbymchenry/codegraph, MIT) before the model starts.
A small model given CodeGraph as a tool does not use it. Here code reads the map and hands over short, exact facts instead.
Turn it on by listing project folders that have been through `codegraph init`, in config.json:  "code_maps": ["~/code/my-app"]
The map is opened read-only. Nothing is sent anywhere."""
import collections, os, re, sqlite3
ABOUT = re.compile(r"\b(function|method|func|struct|class|enum|protocol|type|property|file|files|calls?|called|callers?|uses?|used|declared|defined|code|swift|module|cases?|conforms?|breaks?|affected|depends?|returns?|implements?|where|change|changing|rename)\b", re.I)
KINDS = ("function", "method", "struct", "class", "enum", "protocol", "interface", "type_alias", "field", "property", "constant", "variable")
def _open(root):
    p = os.path.join(root, ".codegraph", "codegraph.db"); return sqlite3.connect("file:" + p.replace("\\", "/").replace("?", "%3f").replace("#", "%23") + "?mode=ro", uri=True, timeout=2) if os.path.exists(p) else None
def _names(q): return [w for w in dict.fromkeys(re.findall(r"\b[A-Za-z_]\w{3,}\b", q)) if re.search(r"[a-z\d][A-Z]|_", w) or re.search(r"\b(?:function|method|func|struct|class|enum|protocol|type|property)(?: called| named)?\s+[`'\"]?" + re.escape(w) + r"\b", q)]
class Map:
    def __init__(self, root, db): self.root, self.db = root, db; self.src = {}
    def find(self, name, kinds=KINDS): return self.db.execute(f"select id,kind,name,file_path,start_line,end_line,signature,return_type from nodes where name=? and kind in ({','.join('?' * len(kinds))}) order by file_path limit 12", (name, *kinds)).fetchall()
    def line(self, path, n):
        if path not in self.src:
            try: self.src[path] = open(os.path.join(self.root, path), encoding="utf-8", errors="replace").read().splitlines()
            except OSError: self.src[path] = []
        L = self.src[path]; return L[n - 1].strip()[:220] if 0 < n <= len(L) else ""
    def callers(self, ids): return self.db.execute(f"select distinct n.id,n.kind,n.name,n.file_path,n.start_line from edges e join nodes n on n.id=e.source where e.kind in ('calls','instantiates') and e.target in ({','.join('?' * len(ids))}) order by n.file_path limit 40", ids).fetchall() if ids else []
    def callees(self, ids): return self.db.execute(f"select distinct n.id,n.kind,n.name,n.file_path,n.start_line from edges e join nodes n on n.id=e.target where e.kind='calls' and e.source in ({','.join('?' * len(ids))}) order by n.name limit 60", ids).fetchall() if ids else []
    def cases(self, r):
        """Enum cases read from the source: the map keeps only the first when several share a line"""
        if r[1] != "enum" or not r[3].endswith(".swift"): return []
        self.line(r[3], 1); out = []
        for l in self.src[r[3]][r[4] - 1:r[5]]:
            g = re.match(r"\s*(?:indirect\s+)?case\s+(?!\.|let\b|var\b|\")(.+?)\s*(?://.*)?$", l)
            if g and not g[1].endswith(":") and "return" not in g[1]: out += [w for x in re.split(r",(?![^()]*\))", g[1]) if (w := re.match(r"`?\w+", x.strip())) and (w := w[0].strip("`"))]
        return out
    def inside(self, i): return self.db.execute("select n.id,n.kind,n.name,n.file_path,n.start_line,n.return_type from edges e join nodes n on n.id=e.target where e.kind='contains' and e.source=? order by n.start_line limit 80", (i,)).fetchall()
def _route(m, a, b, most=4):
    """Shortest ways from one function to another, following the calls."""
    goal = {r[2] for r in b}; seen = {r[0] for r in a}; front = [[(r[0], r[2], r[3])] for r in a]; out = []
    for _ in range(most):
        nxt = []
        for path in front[:300]:
            for r in m.callees([path[-1][0]]):
                step = path + [(r[0], r[2], r[3])]
                if r[2] in goal: out.append(step)
                elif r[0] not in seen: seen.add(r[0]); nxt.append(step)
        if out: return out[:4]
        front = nxt
    return out
def _type_of(m, r):
    t = r[5] if len(r) > 5 and r[5] else None; l = m.line(r[3], r[4]); g = re.search(r"\b" + re.escape(r[2]) + r"\s*:\s*([\w.\[\]:?<>, ]+?)\s*(?:=|\{|$|//)", l); return (g[1].strip() if g else t), l
def answer(q, roots):
    """Short facts for a question about code, or None when no mapped project knows the names in it."""
    if not roots or not ABOUT.search(q): return None
    names = _names(q)[:6]
    for root in map(os.path.expanduser, roots if names else []):
        db = _open(root)
        if not db: continue
        m = Map(root, db); hit = [(n, m.find(n)) for n in names]; known = [(n, r) for n, r in hit if r]
        if not known: db.close(); continue
        out = []; low = q.lower(); funcs = [(n, [x for x in r if x[1] in ("function", "method")]) for n, r in known]; funcs = [(n, r) for n, r in funcs if r]; types = [(n, [x for x in r if x[1] in ("struct", "class", "enum", "protocol", "interface", "type_alias")]) for n, r in known]; types = [(n, r) for n, r in types if r]
        if len(funcs) > 1:
            for a, b in ((funcs[0], funcs[1]), (funcs[1], funcs[0])):
                R = _route(m, a[1], b[1])
                if R: out.append(f"How {a[0]} reaches {b[0]}: " + " Another way: ".join(" calls ".join(s[1] for s in p) + "." for p in R) + (" In between: " + ", ".join(dict.fromkeys(s[1] for p in R for s in p[1:-1])) + "." if any(len(p) > 2 for p in R) else " It calls it directly.")); break
        for n, r in types:
            for x in r[:3]:
                kids = m.inside(x[0]); cases = m.cases(x) or [k[2] for k in kids if k[1] == "enum_member"]; fields = [k for k in kids if k[1] in ("field", "property", "constant", "variable")]; meth = [k for k in kids if k[1] in ("method", "function")]
                out.append(f"{x[1]} {n} is declared in {x[3]}, line {x[4]}." + (f" It has {len(cases)} cases: {', '.join(cases)}." if cases else ""))
                ask = [k for k in fields if k[2] in names or re.search(r"\b" + re.escape(k[2]) + r"\b", q)]
                for k in ask[:3]:
                    t, l = _type_of(m, k); out.append(f"{n}.{k[2]} has the type {t}. The line is: {l}"); parts = [p for p in re.findall(r"[A-Z]\w+", t or "")]
                    for p in parts:
                        for d in m.find(p, ("struct", "class", "enum", "protocol", "interface", "type_alias"))[:3]: out.append(f"The type {p} is declared in {d[3]}, line {d[4]}.")
                if not ask and fields: out.append(f"{n} has {len(fields)} stored or computed properties: {', '.join(k[2] for k in fields[:30])}." + (f" Its functions: {', '.join(k[2] for k in meth[:20])}." if meth else ""))
            if re.search(r"conform|implement|adopt|subclass|inherit", low):
                W = sorted({g for (p,) in db.execute("select path from files") if (T := "\n".join(m.src.get(p) or (m.line(p, 1), m.src.get(p, []))[1])) and n in T for g in re.findall(r"\b(?:struct|class|enum|actor|extension)\s+(\w+)\s*(?:<[^>]*>)?\s*:\s*[^{\n]*\b" + re.escape(n) + r"\b", T)}); out.append(f"Types that conform to {n}: {', '.join(W) or 'none found'}.")
            use = m.callers([x[0] for x in r])
            if use and re.search(r"\bus(e|es|ed|ing)\b|creat|chang|affect|break|depend|where", low): out.append(f"{n} is created or called in: {', '.join(sorted({u[3] for u in use}))}.")
        for n, r in funcs:
            for x in r[:3]: out.append(f"{x[1]} {n} is declared in {x[3]}, line {x[4]}" + (f", signature {x[6][:160]}" if x[6] else "") + (f", returns {x[7]}" if x[7] else "") + f". The line is: {m.line(x[3], x[4])}")
            up = m.callers([x[0] for x in r]); by = collections.defaultdict(list); [by[u[3]].append(u[2]) for u in up]
            out.append((f"{n} is called in {len(by)} file{'s' if len(by) != 1 else ''}: " + "; ".join(f"{f} (by {', '.join(dict.fromkeys(v))})" for f, v in by.items()) + ".") if up else f"Nothing in the map calls {n}.")
            if up and re.search(r"caller|second|affect|break|chang|those|depend|impact", low):
                S = [f"{u[2]} is called by " + ", ".join(dict.fromkeys(f"{w[2]} in {w[3]}" for w in v)) for u in up[:12] if (v := m.callers([u[0]]))]; F = sorted({w[3] for u in up[:12] for w in m.callers([u[0]])}); out.append(f"One step further out, the callers of those callers are in: {', '.join(F) or 'nowhere'}. " + ". ".join(S) + ("." if S else ""))
            down = m.callees([x[0] for x in r])
            if down and len(funcs) < 2: out.append(f"{n} calls: {', '.join(dict.fromkeys(d[2] for d in down[:30]))}.")
        db.close(); text = "\n".join(dict.fromkeys(out))[:5200]; return f"Project {os.path.basename(root.rstrip('/'))}\n{text}" if out else None
    return None
