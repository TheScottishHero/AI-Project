"""codebench.py SEED FOLDER=PROFILE...   Questions about a Swift project, marked against a plain text search. Shows what a code map such as CodeGraph is worth.
OUT=file.jsonl sets where the records go. Each folder is its own copy of the same project."""
import collections, json, os, random, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import compare
def load(root):
    T = {}
    for d, s, f in os.walk(root):
        s[:] = [x for x in s if not x.startswith(".") and x not in ("build", "DerivedData")]
        for n in f:
            if n.endswith(".swift"): T[os.path.relpath(os.path.join(d, n), root)] = re.sub(r"//.*", "", open(os.path.join(d, n), encoding="utf-8", errors="replace").read())
    return T
def questions(root, seed):
    T = load(root); r = random.Random(seed); decl = collections.defaultdict(list); fn = collections.defaultdict(list); conf = collections.defaultdict(set); own = lambda f: os.path.basename(f)
    for f, s in T.items():
        for m in re.finditer(r"\b(struct|class|enum|actor|protocol) ([A-Z]\w+)", s): decl[m[2]].append((m[1], f))
        for m in re.finditer(r"\bfunc ([a-z]\w{7,})\s*[(<]", s): fn[m[1]].append(f)
        for m in re.finditer(r"\b(?:struct|class|enum|actor|extension) ([A-Z]\w+)\s*:\s*([^{]+)\{", s): [conf[p.strip()].add(m[1]) for p in m[2].split(",")]
    one = [(n, v[0][0], v[0][1]) for n, v in decl.items() if len(v) == 1]; name = lambda x: r"\b" + re.escape(x) + r"\b"; Q = []
    for n, k, f in r.sample([x for x in one if x[1] != "protocol"], 4): Q.append(("where is it", f"In which file is the {k} {n} declared?", [name(own(f))]))
    used = lambda n: [f for f, s in T.items() if re.search(r"(?<!func )\b" + n + r"\s*\(", s)]; C = [(n, v[0], used(n)) for n, v in fn.items() if len(v) == 1]; C = [(n, f, u) for n, f, u in C if 2 <= len(u) <= 4]
    for n, f, u in r.sample(C, min(6, len(C))): Q.append(("who calls it", f"Which files contain calls to the function {n}? List every file name.", [name(own(x)) for x in u]))
    P = [(p, c) for p, c in conf.items() if p in decl and decl[p][0][0] == "protocol" and 2 <= len(c) <= 6]
    for p, c in r.sample(P, min(4, len(P))): Q.append(("what conforms", f"Which types conform to the protocol {p}? List every type name.", [name(x) for x in c]))
    E = []
    for n, k, f in one:
        m = re.search(r"\benum " + n + r"\b[^{]*\{([^{}]*)\}", T[f]) if k == "enum" else None
        if m and (c := [x for l in re.findall(r"\bcase ([^\n]+)", m[1]) for x in l.split(",") if x.strip()]) and 4 <= len(c) <= 14 and "(" not in m[1]: E.append((n, len(c)))
    for n, c in r.sample(E, min(4, len(E))): Q.append(("count the cases", f"How many cases does the enum {n} have?", [compare.num(c)]))
    S = []
    for n, k, f in one:
        m = re.search(r"\bstruct " + n + r"\b[^{]*\{([^{}]*)", T[f]) if k == "struct" else None
        if m: S += [(n, a, b.strip()) for a, b in re.findall(r"\b(?:let|var) (\w+)\s*:\s*([A-Z][\w.\[\]?]*)\s*(?:=|\n)", m[1])]
    for n, a, b in r.sample(S, min(4, len(S))): Q.append(("what type", f"In the struct {n}, what is the type of the property {a}?", [re.escape(b)]))
    return [(k, "Look in the Swift project in the current folder. " + q, w) for k, q, w in Q]
def hard(root, seed):
    """Questions that need several steps: who sits between two functions, where a property's type is declared, who depends on the callers."""
    T = load(root); r = random.Random(seed); own = os.path.basename; name = lambda x: r"\b" + re.escape(x) + r"\b"; body = {}; files = {}; seen = collections.Counter(); decl = collections.defaultdict(list)
    for f, s in T.items():
        for m in re.finditer(r"\b(struct|class|enum|actor) ([A-Z]\w+)", s): decl[m[2]].append(f)
        for m in re.finditer(r"\bfunc ([a-z]\w{6,})\s*[(<]", s):
            seen[m[1]] += 1; i = s.find("{", m.end()); d = 0
            for j in range(i, len(s)):
                d += (s[j] == "{") - (s[j] == "}")
                if d == 0: break
            body[m[1]] = s[i:j]; files[m[1]] = f
    U = [n for n in body if seen[n] == 1 and re.search(r"[a-z][A-Z]", n)]; calls = {n: {x for x in re.findall(r"\b([a-z]\w{6,})\s*\(", body[n]) if x in set(U) and x != n} for n in U}; by = collections.defaultdict(set); [by[x].add(n) for n in U for x in calls[n]]; Q = []
    C = [(a, {b for b in calls[a] if c in calls[b]}, c) for a in U for b0 in calls[a] for c in calls[b0] if c != a and c not in calls[a]]; C = [x for x in {(a, c): (a, b, c) for a, b, c in C}.values() if len(x[1]) == 1 and len({files[x[0]], files[x[2]], files[next(iter(x[1]))]}) >= 2]
    for a, b, c in r.sample(sorted(C, key=lambda x: (x[0], x[2])), min(6, len(C))): Q.append(("what is in between", f"The function {a} reaches the function {c} by calling one function in between. What is that function in between called?", [name(next(iter(b)))]))
    P = []
    for n, fs in decl.items():
        if len(fs) == 1 and (m := re.search(r"\bstruct " + n + r"\b[^{]*\{([^{}]*)", T[fs[0]])): P += [(n, p, t, decl[t][0]) for p, t in re.findall(r"\b(?:let|var) (\w+)\s*:\s*\[?([A-Z]\w+)", m[1]) if len(decl.get(t, [])) == 1 and decl[t][0] != fs[0]]
    for n, p, t, f in r.sample(sorted(P), min(5, len(P))): Q.append(("follow the type", f"The struct {n} has a property called {p}. In which file is the type of that property declared?", [name(own(f))]))
    H = [(x, {files[c2] for c in by[x] for c2 in by[c]}) for x in U]; H = [(x, fs) for x, fs in H if 1 <= len(fs) <= 3 and any(f != files[x] for f in fs)]
    for x, fs in r.sample(sorted(H, key=lambda y: y[0]), min(5, len(H))): Q.append(("callers of the callers", f"Find every function that calls {x}. Then find what calls those functions. In which files are those second-level callers? List the file names.", [name(own(f)) for f in fs]))
    return [(k, "Look in the Swift project in the current folder. " + q, w) for k, q, w in Q]
def facts(root, q):
    """Code asks the map first: what every name in the question is, who calls it, and who calls those. The model never has to choose a tool."""
    C = os.path.expanduser(os.environ["CODEGRAPH"]); run = lambda *a: subprocess.run([C, *a], cwd=root, capture_output=True, text=True, env={**os.environ, "CODEGRAPH_TELEMETRY": "0", "NO_COLOR": "1"}, timeout=30).stdout.strip(); out = []
    names = [w for w in dict.fromkeys(re.findall(r"\b(?:[a-z]+[A-Z]\w*|[A-Z][a-z]+[A-Z]\w*|[a-z]+\d\w*[A-Z]\w*)\b", q))][:3]
    for n in names:
        node = run("node", n); out.append(node[:3500]); up = run("callers", n)[:1500]; out.append(up)
        for c in list(dict.fromkeys(re.findall(r"(?m)^(?:method|function|\w+)\s+(?:\w+::)?([a-z]\w{5,})", up)))[:6]:
            if c != n: out.append(run("callers", c)[:900])
    p = re.search(r"property called (\w+)", q)
    if p and names:
        src = run("node", names[0], "--code") or ""; m = re.search(r"\b(?:let|var) " + p[1] + r"\s*:\s*\[?([\w.]+)", src) or re.search(r"\b(?:let|var) " + p[1] + r"\s*:\s*\[?([\w.]+)", "\n".join(open(os.path.join(root, x), encoding="utf-8", errors="replace").read() for x in re.findall(r"\*\*Location:\*\* ([^:\n]+)", out[0])[:1]))
        if m: out.append(f"{names[0]}.{p[1]} has the type {m[1]}"); out.append(run("node", m[1].split(".")[0])[:500])
    return "\n\n".join(x for x in out if x)[:9000]
def fresh(root, seed):
    """Kinds of question the code map plugin was never prepared for."""
    T = load(root); r = random.Random(seed); own = os.path.basename; name = lambda x: r"\b" + re.escape(x) + r"\b"; Q = []; fn = collections.defaultdict(list)
    for f, s in T.items():
        for m in re.finditer(r"\bfunc ([a-z]\w*[A-Z]\w*)\s*\(([^()]*)\)\s*(?:async\s*)?(?:throws\s*)?->\s*([A-Z]\w+)\s*\{", s): fn[m[1]].append((f, m[2], m[3]))
    one = [(n, *v[0]) for n, v in fn.items() if len(v) == 1 and len(n) > 8]
    for n, f, p, t in r.sample(one, 4): Q.append(("what it returns", f"What type does the function {n} return?", [name(t)]))
    for n, f, p, t in r.sample([x for x in one if 2 <= x[2].count(":") <= 5 and "->" not in x[2] and "[" not in x[2]], 4): Q.append(("how many inputs", f"How many parameters does the function {n} take?", [compare.num(p.count(":"))]))
    size = {f: len(re.findall(r"\bfunc \w+", s)) for f, s in T.items()}
    for f in r.sample([f for f, c in size.items() if 4 <= c <= 12 and sum(own(x) == own(f) for x in T) == 1], 4): Q.append(("count the functions", f"How many functions are declared in the file {own(f)}?", [compare.num(size[f])]))
    return [(k, "Look in the Swift project in the current folder. " + q, w) for k, q, w in Q]
if __name__ == "__main__":
    seed = int(sys.argv[1]); out = os.environ.get("OUT", "codebench.jsonl"); R = collections.defaultdict(list); real = subprocess.run
    pairs = [x.split("=") for x in sys.argv[2:]]; R0 = os.path.expanduser(pairs[0][0]); K = os.environ.get("KINDS_OF", "easy").split(","); Q = [q for k, g in (("easy", questions), ("hard", hard), ("fresh", fresh)) if k in K for q in g(R0, seed)]
    if pairs[0][1] == "show": [print(*q, sep=" | ") for q in Q]; sys.exit()
    for root, p in pairs:
        root = os.path.expanduser(root); compare.subprocess.run = lambda a, *x, **k: real(a, *x, **({**k, "cwd": root} if a and str(a[0]).endswith(("hermes", "hermes.exe")) else k))
        for kind, q, w in Q:
            a, m = compare.ask(p, q + ("\n\nFacts from the code map of this project, already looked up for you and correct:\n" + facts(root, q) + "\n\nAnswer the question from these facts." if p in os.environ.get("PRE", "").split(",") else "")); ok = all(re.search(x, a) for x in w); L = os.path.join(compare.HOME, "profiles", p, "logs", "agent.log"); R[p].append(rec := dict(profile=p, kind=kind, ok=ok, q=q, want=w, answer=a[-700:], **m)); open(out, "a", encoding="utf-8").write(json.dumps(rec) + "\n"); print("ok " if ok else "BAD", p, kind, m["sec"], m["calls"], m["read"], "" if ok else f"want {w} got {a[-160:]!r}".encode("ascii", "replace").decode(), flush=True)
        x = R[p]; n = len(x); print(f"== {p}: {sum(r['ok'] for r in x)}/{n} right | {sum(r['sec'] for r in x) / n:.1f}s | {sum(r['calls'] for r in x) / n:.1f} model calls | read {sum(r['read'] for r in x) // n} | wrote {sum(r['wrote'] for r in x) // n}", flush=True)
    print("CODEDONE", flush=True)
