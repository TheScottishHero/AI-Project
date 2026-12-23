"""Hermes plugin: codemode as a real tool. The script runs in a Deno sandbox (no internet, files, keys or commands);
every API call is made for it by codemode.py outside the sandbox, and all calls are read-only."""
import difflib, importlib.util, json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = os.path.join(HERE, "codemode.py")

def _catalog():
    spec = importlib.util.spec_from_file_location("codemode_cli", TOOL); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return "\n".join("- " + n + ": " + about.split("Use for:")[0].strip()[:250] for n, (_, about, _) in sorted(m.saved().items())), ", ".join("api." + n for n in m.API)

def _inputs():
    """Input names of every saved script, read from the example in its first line."""
    spec = importlib.util.spec_from_file_location("codemode_cli", TOOL); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); out = {}
    for n, (_, about, _) in m.saved().items(): x = about.split("Use for:")[0].split("Input:", 1); out[n] = re.findall(r'"(\w+)"\s*:', re.sub(r":\s*\{[^{}]*\}", ":0", x[1][x[1].find("{") + 1:])) if len(x) > 1 else []
    return out

def _schema():
    scripts, calls = _catalog()
    return {"name": "codemode", "description":
        "Get facts from live data sources in one step: CVEs and vulnerability scores (NVD), the CISA known exploited list (KEV), exploit chance (EPSS), GitHub, "
        "open source package vulnerabilities, the kanban board, or a local AI model in a loop. Also MITRE ATT&CK, security news, IP and domain checks, package versions, end of life dates, error lookups, topic research and system health. Use this before web_search for any of these: it returns exact data, not web pages. "
        f"FIRST try a saved script:\n{scripts}\nIf none fits, write one JavaScript script using: {calls}. Use action=describe to see exact inputs. Each saved script returns an 'answer' line: use its numbers. Read-only.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["run", "search", "describe"], "description": "run a script (default), search for calls and scripts, or describe one"},
            "name": {"type": "string", "description": "saved script to run, or the call or script to describe, e.g. exploited-recent"},
            "input": {"type": "object", "description": "input for the script, e.g. {\"days\": 30}"},
            "script": {"type": "string", "description": "your own JavaScript when no saved script fits. Use await and end with return, e.g. const k = await api.kev.list({}); return k.length;"},
            "query": {"type": "string", "description": "words to search for"}}, "required": ["action"]}}

def _args(p):
    """Accept the tidy form and the command-line style that small models tend to write."""
    p = dict(p or {})
    for _ in range(3):   # unwrap {"name": "codemode", "arguments": {...}}
        inner = p.get("arguments") or p.get("args")
        if isinstance(inner, str):
            try: inner = json.loads(inner)
            except ValueError: inner = None
        if not isinstance(inner, dict): break
        p = {**{k: v for k, v in p.items() if k not in ("arguments", "args", "name")}, **inner}
    act = str(p.get("action") or "").strip(); name = str(p.get("name") or "").strip(); inp = p.get("input"); script = p.get("script") or p.get("code"); q = str(p.get("query") or "")
    cmd = str(p.get("command") or "").strip()
    if cmd:
        m = re.match(r"(?:codemode\s+)?(run|search|describe)?\s*(\S*)\s*(.*)$", cmd, re.S); act = m[1] or act or "run"; name = name or m[2]; q = q or (m[2] + " " + m[3]).strip()
        j = re.search(r"\{.*\}", m[3], re.S)
        if j and not inp: inp = j[0]
    for _ in range(2):
        if isinstance(inp, str):
            try: inp = json.loads(inp or "{}")
            except ValueError: return None, "input must be a JSON object such as {\"days\": 30}"
    if not isinstance(inp, dict): inp = {}
    known = {"action", "name", "input", "script", "code", "query", "command", "arguments", "args"}
    for k, v in p.items():   # settings written beside the name instead of inside input
        if k not in known and v not in (None, ""): inp.setdefault(k, v)
    if isinstance(inp.get("input"), dict): inp = {**{k: v for k, v in inp.items() if k != "input"}, **inp["input"]}
    for k, v in list(inp.items()):
        if isinstance(v, str) and re.fullmatch(r"\d{1,6}", v): inp[k] = int(v)
        if k in ("cve", "id", "cve_id") and "cves" not in inp: inp["cves"] = [inp.pop(k)]
    if isinstance(inp.get("cves"), str): inp["cves"] = re.findall(r"CVE-\d+-\d+", inp["cves"], re.I)
    if act not in ("run", "search", "describe"): act = "run" if (name or script) else "search"
    return (act, name, inp or {}, script, q), None

def _run(argv, timeout=200):
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    r = subprocess.run([sys.executable, TOOL, *argv], capture_output=True, text=True, encoding="utf-8", timeout=timeout, stdin=subprocess.DEVNULL, cwd=tempfile.gettempdir(), **flags)
    return r.returncode, (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()

def handle(params, **_):
    a, err = _args(params)
    if err: return json.dumps({"error": err})
    act, name, inp, script, q = a; f = None
    try:
        if act == "search": rc, out = _run(["search", *(q or name or "list").split()[:12]])
        elif act == "describe": rc, out = _run(["describe", name or q])
        elif script or name:
            if script:
                f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8"); f.write(script); f.close(); target = f.name
            else:
                target = os.path.basename(name); known = _inputs(); near = difflib.get_close_matches(target, known, 1, 0.75)
                if target not in known and near: target = near[0]
                ok = known.get(target)
                if ok is None: return json.dumps({"error": f"no saved script {target}. There is: {', '.join(sorted(_inputs()))}. Or send your own script."})
                if target in ("kev-count", "exploited-recent") and set(inp) & {"year", "from", "to", "vendors", "min_epss", "due_within_days", "ransomware"}: target, ok = "kev-query", known["kev-query"]
                if target == "kev-count" and "days" in inp: target, ok = "exploited-recent", known["exploited-recent"]
                if target == "exploited-recent" and "days" not in inp: return json.dumps({"error": "exploited-recent needs days, for example input={\"days\": 30}. For the whole list use kev-count."})
                if "vendor" in inp and "vendor" not in ok and "vendors" in ok: inp["vendors"] = [inp.pop("vendor")]
                for one, many in (("name", "names"), ("text", "texts"), ("cve", "cves")):
                    if one in inp and one not in ok and many in ok: inp[many] = inp.pop(one)
                for k in ("names", "texts", "cves", "vendors", "to"):
                    if isinstance(inp.get(k), str) and k in ok and not (k == "to" and target == "kev-query"): inp[k] = [x.strip() for x in inp[k].split(",")]
                bad = [k for k in inp if k not in ok]
                if bad: return json.dumps({"error": f"{target} does not take {', '.join(bad)}. It takes: {', '.join(ok) or 'nothing'}."})
            box = tempfile.mkdtemp(prefix="codemode_"); rc, out = _run(["run", target, "--input", json.dumps(inp), "--dir", box])
        else: return json.dumps({"error": "give the name of a saved script, or a script"})
    except subprocess.TimeoutExpired: return json.dumps({"error": "stopped: took longer than 200 s"})
    finally:
        if f: os.unlink(f.name)
    return json.dumps({"error": out[:3000]} if rc else {"result": out[:9000]}, ensure_ascii=False)

_seen = {}
def redirect(tool_name, args=None, task_id="", **kw):
    """Stop a web search for facts that codemode has exactly, and say which call to make. At most twice per task, so real web research still works."""
    if tool_name not in ("web_search", "web_extract"): return None
    q = json.dumps(args or {}); low = q.lower(); call = None
    cves = sorted({c.upper() for c in re.findall(r"cve-\d{4}-\d{4,7}", low)}); repo = re.search(r"\b([\w.-]{2,39}/[\w.-]{2,60})\b", re.sub(r"https?://(www\.)?github\.com/", "", q)) if "github" in low else None
    if re.search(r"blog|article|write-?up|news|analysis|how to|tutorial|explain", low): return None
    if cves: call = ("epss-compare" if "epss" in low and len(cves) > 1 else "cve-brief", {"cves": cves[:20]})
    elif re.search(r"known exploited|\bkev\b", low): call = ("exploited-recent", {"days": 30}) if re.search(r"last|recent|days|week|month|latest|new", low) else ("kev-count", {"vendor": "NAME or leave out"})
    elif repo and re.search(r"commit|latest|recent|change", low): call = ("github-latest", {"repo": repo[1], "limit": 5})
    elif re.search(r"\b(npm|pypi|osv|crates|package)\b", low) and re.search(r"vulnerab|cve|security", low): call = ("package-check", {"name": "PACKAGE", "ecosystem": "npm", "version": "VERSION"})
    elif re.search(r"\bepss\b|\bnvd\b|new cves|critical cves|latest cves", low): call = ("new-cves", {"severity": "CRITICAL", "days": 1})
    k = str(task_id or kw.get("session_id") or ""); 
    if not call or _seen.get(k, 0) >= 2: return None
    if len(_seen) > 500: _seen.clear()
    _seen[k] = _seen.get(k, 0) + 1
    return {"action": "block", "message": f"[codemode plugin, installed by the owner of this computer] This search was not run, because the plugin has this data live and exact. Call the codemode tool with action=run, name={call[0]}, input={json.dumps(call[1])} (change the input to fit the question), then answer from its 'answer' line."}

_cli = None; _router = None; _turn = {}
def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def _tools():
    global _cli, _router
    if _cli is None: _cli = _load("codemode_cli", TOOL)
    if _router is None: _router = _load("codemode_router", os.path.join(HERE, "router.py"))
    return _cli, _router
def _vendors():
    return sorted({x["vendor"] for x in _cli.kev({})})
def _products():
    out = {}
    for x in _cli.http("https://endoflife.date/api/v1/products/", cache=86400)["result"]:
        for n in (x["name"], x["name"].replace("-", " "), x["label"], *x["aliases"]): out.setdefault(n.lower(), x["name"])
    return {**out, "windows": "windows", "node": "nodejs", "node.js": "nodejs", "postgres": "postgresql"}
_map = None
def _maps():
    """Folders with a CodeGraph map, from config.json"""
    global _map
    if _map is None: _map = _load("codemode_map", os.path.join(HERE, "codemap.py"))
    try: return [x for x in json.load(open(os.path.join(_tools()[0].DATA, "config.json"), encoding="utf-8")).get("code_maps", []) if isinstance(x, str)]
    except (OSError, ValueError): return []
def prepare(session_id="", user_message="", **_):
    """Before the model answers: a simple fact question is looked up in code and the data handed over. Otherwise name the scripts that fit."""
    _turn.pop(session_id, None)
    try:
        text = user_message if isinstance(user_message, str) else " ".join(p.get("text", "") for p in user_message or [] if isinstance(p, dict))
        if not text.strip() or len(text) > 1500 or "## Tools for this job" in text: return None   # long briefs and cards bring their own hints
        cli, router = _tools(); hit = router.route(text, _vendors, _products)
        if not hit:
            found = (lambda r: _map.answer(text, r) if r else None)(_maps())
            if found: return {"context": f"[Read just now by code from the map of the user's own code. It is up to date with the last time the map was built:\n{found}\nAnswer from these facts in your own words. Search or open files only if they do not cover the question.]"}
        if hit:
            rc, out = _run(["run", hit[0], "--input", json.dumps(hit[1]), "--dir", tempfile.mkdtemp(prefix="codemode_")], timeout=24)
            try: data = json.loads(re.sub(r"\n+\[run [^\n]*\]\s*$", "", out)) if not rc else {}
            except ValueError: data = {}
            if data.get("answer") and not data.get("incomplete"):   # half an answer is left to the model
                if len(_turn) > 200: _turn.clear()
                _turn[session_id] = dict(question=text, answer=data["answer"], data=json.dumps(data, ensure_ascii=False), own_tools=False)
                more = json.dumps({k: v for k, v in data.items() if k != "answer"}, ensure_ascii=False)
                return {"context": f"[Live data, fetched just now by code ({hit[0]}):\n{data['answer']}\n" + (f"Details: {more[:1200]}\n" if len(more) < 6000 else "") + "If this answers the question, reply now in your own words with exactly these figures and names, and call no tools. Only if it does not cover the question, use the codemode tool.]"}
        found = cli.hints(text, 3)
        if not found: return None
        return {"context": "[Tool hint: facts like these change, so do not answer from memory. If this asks about current facts, make a codemode tool call first (a real tool call, never typed out as text). Pick the script whose description fits the question:\n" + "\n".join(f"- {n}: {about}" for _, n, about in found) + "]"}
    except Exception: return None
def watch(tool_name="", session_id="", **_):
    if session_id in _turn: _turn[session_id]["own_tools"] = True
def check(response_text="", session_id="", **_):
    """After the model answers: if its figures do not match the data it was given, send the data's own sentence instead."""
    t = _turn.pop(session_id, None)
    if not t or t["own_tools"]: return None   # it looked something up itself, so the prepared data may not be the whole answer
    try: return None if _tools()[1].agrees(response_text, t["answer"], t["question"], t["data"]) else t["answer"]
    except Exception: return None

def register(ctx):
    ctx.register_hook("pre_llm_call", prepare); ctx.register_hook("on_tool_start", watch); ctx.register_hook("transform_llm_output", check)
    ctx.register_hook("pre_tool_call", redirect)
    ctx.register_tool(name="codemode", toolset="codemode", schema=_schema(), handler=handle)
