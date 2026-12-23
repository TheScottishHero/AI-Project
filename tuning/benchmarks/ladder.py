"""ladder.py SEED FOLDER STEP=PROFILE...   One mixed exam, facts about the world and questions about a Swift project, for each step of a setup.
A step named map also switches the code map on in codemode's config.json and puts it back afterwards. OUT=file.jsonl sets where the records go."""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import codebench, compare
seed = int(sys.argv[1]); root = os.path.expanduser(sys.argv[2]); out = os.environ.get("OUT", "ladder.jsonl"); real = subprocess.run; CFG = os.path.join(compare.HOME, "codemode", "config.json")
compare.subprocess.run = lambda a, *x, **k: real(a, *x, **({**k, "cwd": root} if a and str(a[0]).endswith(("hermes", "hermes.exe")) else k))
World = [("world", k, q, w) for k, q, w in compare.questions(seed) + compare.unseen(seed) + compare.unseen2(seed)]; Code = [("code", k, q, (lambda w=w: w)) for g in (codebench.questions, codebench.hard, codebench.fresh) for k, q, w in g(root, seed)]; new = lambda k: k.startswith("new:") or k in ("what it returns", "how many inputs", "count the functions")
print(len(World), "world,", len(Code), "code", flush=True); old = open(CFG, encoding="utf-8").read(); S = {}
try:
    for step, p in [x.split("=") for x in sys.argv[3:]]:
        c = json.loads(old); c["code_maps"] = [os.environ["MAP"]] if step == "map" else []; open(CFG, "w", encoding="utf-8").write(json.dumps(c, indent=1)); R = []
        for part, kind, q, want in World + Code:
            try: w = want()
            except Exception as e: print("skipped, source failed:", kind, type(e).__name__, flush=True); continue
            a, m = compare.ask(p, q)
            if not a and not m["calls"]: time.sleep(5); a, m = compare.ask(p, q)
            ok = all(re.search(x, a, re.I if part == "world" else 0) for x in w); R.append(r := dict(step=step, profile=p, part=part, kind=kind, unprepared=new(kind), ok=ok, q=q, want=w, answer=a[-600:], **m)); open(out, "a", encoding="utf-8").write(json.dumps(r) + "\n")
            if not ok: print("BAD", step, kind, m["sec"], a[-110:].replace("\n", " ").encode("ascii", "replace").decode(), flush=True)
        n = len(R); f = lambda x: f"{sum(r['ok'] for r in x)}/{len(x)}"; print(f"== {step}: {f(R)} right (world {f([r for r in R if r['part'] == 'world'])}, code {f([r for r in R if r['part'] == 'code'])}, never prepared {f([r for r in R if r['unprepared']])}) | {sum(r['sec'] for r in R) / n:.1f}s | {sum(r['calls'] for r in R) / n:.1f} calls | read {sum(r['read'] for r in R) // n} | wrote {sum(r['wrote'] for r in R) // n}", flush=True)
finally: open(CFG, "w", encoding="utf-8").write(old)
print("LADDERDONE", flush=True)
