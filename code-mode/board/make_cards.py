#!/usr/bin/env python3
"""make_cards.py - turn a project manager's plan into board cards. Checks the whole plan first; creates nothing if any part is wrong.
  make_cards.py --check < plan.json     test the plan only
  make_cards.py < plan.json             create the cards (safe to run twice: the same project and key is never made twice)
  make_cards.py --status PROJECT        where every card of a project is now
  make_cards.py --report PROJECT        the shared handover for every card, built from the board's own records
  make_cards.py --clear finished        archive done cards | --clear all  archive everything except running cards
  make_cards.py --clear PROJECT         archive one project's cards (not running ones)
      add --running to stop and archive running cards too; add --yes to do it (without --yes it only lists them)
plan.json:
{"project": "short-name", "goal": "what was asked for",
 "cards": [{"key": "a", "lane": "light", "title": "...", "task": "full instructions: inputs, absolute paths, expected output",
            "checks": [{"text": "high.json has 4 rows", "command": "test $(jq length /path/high.json) = 4"}, {"text": "Summary is 3 lines"}],
            "needs": ["key of a card that must finish first"], "folder": "/absolute/path (optional)"}]}
lanes (set in make_cards.json): heavy = strongest model (coding, planning, figures that matter) | light = small model (extraction, API reading, small file jobs)
       review = checking finished work | mac-code = coding that needs the Mac's files | mac-build = Mac builds and tests
Every light card automatically gets a second card where a stronger model redoes the job and corrects it.
Cards that need the light card wait for that check. Add "double_check": false to a card only when a mistake would not matter."""
import glob, json, os, re, sqlite3, subprocess, sys, time
WIN = os.name == "nt"
HOME = os.path.join(os.environ["LOCALAPPDATA"], "hermes") if WIN else os.path.expanduser("~/.hermes")
H = next((p for p in (os.path.join(HOME, "bin", "hermes.exe"), os.path.join(HOME, "bin", "hermes.cmd")) if os.path.exists(p)), "hermes") if WIN else os.path.expanduser("~/.local/bin/hermes"); BOARD = "default"
_f = os.path.join(HOME, "make_cards.json"); CFG = json.load(open(_f, encoding="utf-8")) if os.path.exists(_f) else {}
# lanes: name -> Hermes profile that does the work. check_light: a stronger lane redoes every light card. remote_lanes run elsewhere and cannot see local folders.
LANES = CFG.get("lanes") or {"heavy": "default", "light": "default", "review": "default"}
CHECK_LIGHT = CFG.get("check_light", True); REMOTE = CFG.get("remote_lanes", {})
def k(*a):
    p = subprocess.run([H, "kanban", "--board", BOARD, *a], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    if p.returncode: sys.exit("board refused: " + (p.stderr + p.stdout).strip()[-300:])
    return p.stdout
def problems(p):
    e = []
    if not isinstance(p, dict): return ["the plan must be a JSON object"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,40}", str(p.get("project", ""))): e.append("project: use a short lowercase name such as cve-report")
    if not str(p.get("goal", "")).strip(): e.append("goal is missing")
    cs = p.get("cards")
    if not isinstance(cs, list) or not cs: return e + ["cards is empty"]
    if len(cs) > 20: e.append("more than 20 cards: split into phases")
    keys = [c.get("key") for c in cs if isinstance(c, dict)]
    for i, c in enumerate(cs):
        if not isinstance(c, dict): e.append(f"card {i+1} is not an object"); continue
        n = f"card {c.get('key') or i+1}"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", str(c.get("key", ""))) or keys.count(c.get("key")) > 1: e.append(n + ": key missing, odd or used twice")
        if c.get("lane") not in LANES: e.append(f"{n}: lane must be one of {', '.join(LANES)}")
        if not str(c.get("title", "")).strip(): e.append(n + ": title missing")
        if len(str(c.get("task", ""))) < 40: e.append(n + ": task is too short; the worker sees only this text, so include inputs, paths and the expected output")
        ch = c.get("checks")
        if not isinstance(ch, list) or not ch or not all(isinstance(x, dict) and str(x.get("text", "")).strip() for x in ch): e.append(n + ": needs at least one check, each with text")
        elif any("`" in str(x.get("command", "")) or "\n" in str(x.get("command", "")) for x in ch): e.append(n + ": check commands must be one line without backticks")
        elif c.get("lane") == "light" and CHECK_LIGHT and not any(x.get("command") for x in ch): e.append(n + ": light cards need at least one check with a command (small models get some jobs wrong)")
        elif re.search(r"\b(code|function|script|class|module|build|compile|swift|python|refactor|implement)\b", str(c.get("task", "")) + str(c.get("title", "")), re.I) and not any(x.get("command") for x in ch): e.append(n + ": a card that makes code needs a check with a command, so the build is proved to be what was asked for")
        if c.get("folder") and not (os.path.isabs(str(c["folder"])) and os.path.isdir(c["folder"])): e.append(f"{n}: folder does not exist on this machine")
        if c.get("folder") and c.get("lane") in REMOTE: e.append(f"{n}: {c['lane']} cards run on another machine and cannot see that folder; use another lane, or put the data in the task")
        for d in c.get("needs") or []:
            if d not in keys: e.append(f"{n}: needs unknown card {d}")
    if not e:
        need = {c["key"]: set(c.get("needs") or []) for c in cs}
        while need:
            free = [x for x, d in need.items() if not d & set(need)]
            if not free: e.append("cards wait for each other in a circle: " + ", ".join(need)); break
            for x in free: del need[x]
    return e
def tool_hints(text):
    """Which codemode scripts fit this job, so the worker does not have to guess."""
    for f in (os.path.join(HOME, "plugins", "codemode", "codemode.py"), os.path.join(HOME, "skills", "code-first-operations", "scripts", "codemode.py")):
        if os.path.exists(f):
            try: o = subprocess.run([sys.executable, f, "hint", text[:4000]], capture_output=True, text=True, encoding="utf-8", timeout=20, stdin=subprocess.DEVNULL).stdout.strip()
            except (OSError, subprocess.TimeoutExpired): return ""
            return "\n\n## Tools for this job\nThe codemode tool has ready scripts that may fit (action=run, name, input). Try them before the web or your own code:\n" + "\n".join("- " + l for l in o.splitlines()) if o else ""
    return ""
CHECK = """Another worker did the job below. Do not trust it: some of their results are wrong.

THE JOB:
{task}

1. Work out the correct result yourself from the original data, using the tools. Do not start from their answer.
2. Compare it with their files. If anything differs, or a requirement is missed, correct the files in place.
3. In your summary say either "Correct as delivered" or exactly what you changed.
"""
def hms(n): return "unknown" if n is None else f"{int(n)}s" if n < 90 else f"{int(n) // 60}m {int(n) % 60}s"
def model_used(profile, a, b):
    """The model that really answered, from the agent's log (a card can fall back to another model)."""
    if profile in REMOTE.values(): return CFG.get("remote_model", "on the other machine")
    seen = {}
    lo, hi = (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(x)) for x in (a, b or time.time()))
    for f in sorted(glob.glob(os.path.join(HOME, "profiles", profile, "logs", "agent.log*"))):
        try:
            for l in open(f, errors="replace"):
                if lo <= l[:19] <= hi:
                    m = re.search(r"API call #\d+: model=(\S+)", l)
                    if m: seen[m[1]] = seen.get(m[1], 0) + 1
        except OSError: pass
    return ", ".join(f"{m} ({n} calls)" for m, n in sorted(seen.items(), key=lambda x: -x[1])) or "not recorded"
def report(project):
    c = sqlite3.connect("file:" + os.path.join(HOME, "kanban.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=30); c.row_factory = sqlite3.Row
    rows = c.execute("select * from tasks where substr(title,1,?)=? order by created_at, id", (len(project) + 2, f"[{project}]")).fetchall()
    if not rows: sys.exit("no cards for " + project)
    for t in rows:
        runs = c.execute("select * from task_runs where task_id=? order by id", (t["id"],)).fetchall(); u = runs[-1] if runs else None
        try: cl = (json.loads(u["metadata"] or "{}") if u else {}).get("completion_checklist") or {}
        except ValueError: cl = {}
        kids = [x[0] for x in c.execute("select t.title from task_links l join tasks t on t.id=l.child_id where l.parent_id=? and t.status not in ('done','archived')", (t["id"],))]
        ready = max([t["created_at"]] + [x[0] for x in c.execute("select t.completed_at from task_links l join tasks t on t.id=l.parent_id where l.child_id=? and t.completed_at is not null", (t["id"],))])
        text = lambda x: " ".join(str(x or "").split())[:600]
        print(f"## {t['title']} ({t['id']})")
        print("Status:", {"done": "done", "archived": "archived", "blocked": "blocked"}.get(t["status"], "not finished (" + t["status"] + ")"))
        print("Model:", model_used(u["profile"], u["started_at"], u["ended_at"]) if u else "not started")
        print("Result:", text(u["summary"]) if u and u["summary"] else "none yet")
        print("Evidence:", "; ".join(f"{text(x.get('criterion'))[:90]}: {text(x.get('observed'))[:90]} [{'pass' if x.get('passed') else 'FAIL'}]" for x in (cl.get("checks") or [])[:8] if isinstance(x, dict)) or ("see the summary above" if u and u["profile"] in REMOTE.values() else "none recorded"))
        print("Blockers:", text(u["error"] or u["summary"]) if u and t["status"] == "blocked" else "none")
        print("Next:", "; ".join(kids)[:200] or "none")
        print("Times:", f"job {hms(sum((x['ended_at'] or time.time()) - x['started_at'] for x in runs))}, queue {hms(max(0, runs[0]['started_at'] - ready))}" + (f", {len(runs)} runs" if len(runs) > 1 else "") if u else "not started"); print()
def clear(what, running, yes):
    rows = json.loads(k("list", "--json")); rows = rows if isinstance(rows, list) else rows.get("tasks", [])
    rows = [r for r in rows if r["status"] != "archived" and (what == "all" or (what == "finished" and r["status"] == "done") or r.get("title", "").startswith(f"[{what}]"))]
    busy = [r for r in rows if r["status"] == "running"]; go = rows if running else [r for r in rows if r["status"] != "running"]
    for r in go[:40]: print(r["id"], r["status"], "|", r["title"][:70])
    if len(go) > 40: print(f"... and {len(go) - 40} more")
    if busy and not running: print(f"left alone: {len(busy)} running")
    if not yes: print(f"{len(go)} cards would be archived. Nothing changed; add --yes to do it."); return
    if running:
        for r in busy: subprocess.run([H, "kanban", "--board", BOARD, "reclaim", r["id"]], capture_output=True, stdin=subprocess.DEVNULL)
    for i in range(0, len(go), 25): k("archive", *[r["id"] for r in go[i:i + 25]])
    print(f"archived {len(go)} cards (they can be restored)")
def main():
    a = sys.argv[1:]
    for st in (sys.stdout, sys.stderr): st.reconfigure(encoding="utf-8")
    if a[:1] == ["--clear"] and len(a) > 1 and not a[1].startswith("-") and set(a[2:]) <= {"--yes", "--running"}: return clear(a[1], "--running" in a, "--yes" in a)
    if a[:1] == ["--status"] and len(a) == 2:
        rows = json.loads(k("list", "--json")); rows = rows if isinstance(rows, list) else rows.get("tasks", [])
        mine = [r for r in rows if r.get("title", "").startswith(f"[{a[1]}]")]
        for r in mine: print(r["id"], r["status"], r.get("assignee"), "|", r["title"][:80])
        print(f"{sum(r['status'] == 'done' for r in mine)} of {len(mine)} done"); return
    if a[:1] == ["--report"] and len(a) == 2: return report(a[1])
    if a not in ([], ["--check"]): print(__doc__); sys.exit(0 if a and a[0] in ("-h", "--help") else 2)
    try: p = json.load(sys.stdin)
    except ValueError as x: sys.exit(f"plan is not valid JSON: {x}")
    e = problems(p)
    if e: print("PLAN REJECTED, nothing created:\n- " + "\n- ".join(e)); sys.exit(1)
    if a: print(f"plan ok: {len(p['cards'])} cards"); return
    made, left = {}, list(p["cards"])
    while left:
        for c in [c for c in left if all(d in made for d in c.get("needs") or [])]:
            body = f"Project goal: {p['goal']}\n\n{c['task']}{tool_hints(c['title'] + ' ' + c['task'])}\n\nDeliver exactly what is asked, with the exact names given. Run every check below before you finish, fix what fails, and put each check's real output in your evidence.\nFinish with the shared handover format.\n\n## Checklist\n" + "\n".join(f"- [ ] {x['text']}" + (f": `{x['command']}`" if x.get("command") else "") for x in c["checks"]) + "\n"
            cmd = ["create", f"[{p['project']}] {c['title']}", "--assignee", LANES[c["lane"]], "--body", body, "--max-runtime", "3600", "--idempotency-key", f"plan-{p['project']}-{c['key']}", "--created-by", "project-manager", "--json"]
            for d in c.get("needs") or []: cmd += ["--parent", made[d]]
            if c.get("folder"): cmd += ["--workspace", "dir:" + c["folder"]]
            o = k(*cmd); made[c["key"]] = json.loads(o[o.index("{"):])["id"]; left.remove(c)
            print(made[c["key"]], c["lane"], "->", LANES[c["lane"]], "|", c["title"][:70])
            if c["lane"] == "light" and CHECK_LIGHT and c.get("double_check") is not False:
                body = f"Project goal: {p['goal']}\n\n" + CHECK.format(task=c["task"]).rstrip() + tool_hints(c["title"] + " " + c["task"]) + "\n" + body[body.index("\nDeliver exactly what"):]
                cmd = ["create", f"[{p['project']}] Check: {c['title']}", "--assignee", LANES["review"], "--body", body, "--max-runtime", "1800", "--parent", made[c["key"]], "--idempotency-key", f"plan-{p['project']}-{c['key']}-check", "--created-by", "project-manager", "--json"]
                if c.get("folder"): cmd += ["--workspace", "dir:" + c["folder"]]
                o = k(*cmd); made[c["key"]] = json.loads(o[o.index("{"):])["id"]; print(made[c["key"]], "check ->", LANES["review"], "| double-checks the card above")
    print(f"created cards for {len(made)} jobs. Follow them with: make_cards.py --status {p['project']}")
if __name__ == "__main__": main()
