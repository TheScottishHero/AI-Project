"""throughput.py URL MODEL LEVELS [label]   How much work gets done when 1, 2, 3... jobs run side by side, and does it stay right?
Two kinds of job. "code": write a function, which is then run against tests. "agent": read about 9,000 tokens of instructions
(shared, as real agents do) and pull the right figure out of a table. Example: throughput.py http://127.0.0.1:8080/v1 qwen4-35b-a3b 1,2,3,4"""
import concurrent.futures as cf, json, os, random, re, subprocess, sys, tempfile, time, urllib.request as ur
URL, MODEL, LEVELS = sys.argv[1].rstrip("/"), sys.argv[2], [int(x) for x in sys.argv[3].split(",")]; LABEL = sys.argv[4] if len(sys.argv) > 4 else MODEL; EFFORT = os.environ.get("EFFORT", "low"); N = int(os.environ.get("JOBS", "24"))
def ask(system, user, most):
    b = {"model": MODEL, "max_tokens": most, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **({"reasoning_effort": EFFORT} if EFFORT != "none" else {})}; t = time.time()
    with ur.urlopen(ur.Request(URL + "/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=600) as r: d = json.load(r)
    return d["choices"][0]["message"]["content"] or "", d["usage"]["completion_tokens"], d["usage"]["prompt_tokens"], time.time() - t
CODE = [("merge(intervals): merge overlapping or touching [start, end] lists, any order in, sorted out", "assert merge([[3,4],[1,2],[2,3]])==[[1,4]];assert merge([])==[];assert merge([[1,9],[2,3]])==[[1,9]]"),
 ("class LRU(capacity) with get(key) returning -1 on a miss and put(key, value), evicting the least recently used", "c=LRU(2);c.put(1,1);c.put(2,2);assert c.get(1)==1;c.put(3,3);assert c.get(2)==-1;c.put(4,4);assert c.get(1)==-1 and c.get(3)==3"),
 ("topo(graph): graph maps a node to the list of nodes it needs first; return an order with needs first, raise ValueError on a cycle", "r=topo({'a':['b','c'],'b':['c'],'c':[]});assert r.index('c')<r.index('b')<r.index('a')\ntry:\n topo({'x':['y'],'y':['x']});assert False\nexcept ValueError:pass"),
 ("roman(n): integer 1 to 3999 to a Roman numeral", "assert roman(1994)=='MCMXCIV' and roman(4)=='IV' and roman(3999)=='MMMCMXCIX'"),
 ("slug(s): lowercase, letters and digits kept, every other run becomes one hyphen, none at the ends", "assert slug('  Hello,  World! ')=='hello-world' and slug('A--B')=='a-b' and slug('!!')==''"),
 ("parse_duration(s): '1h30m', '45s', '2d4h' to total seconds, ValueError if invalid or empty", "assert parse_duration('1h30m')==5400 and parse_duration('2d4h')==187200 and parse_duration('45s')==45\nfor bad in ('','5x','h'):\n try:\n  parse_duration(bad);assert False\n except ValueError:pass"),
 ("balanced(s): True if (), [] and {} are balanced and properly nested, ignoring other characters", "assert balanced('a(b[c]{d})') and not balanced('(]') and not balanced('((') and balanced('')"),
 ("top_words(text, n): the n most common lowercase words (letters only) as (word, count), ties alphabetical", "assert top_words('b a b c a d',2)==[('a',2),('b',2)] and top_words('',3)==[] and top_words('Hi, hi! yo',1)==[('hi',2)]"),
 ("spiral(matrix): the elements of a rectangular matrix in clockwise spiral order", "assert spiral([[1,2,3],[4,5,6],[7,8,9]])==[1,2,3,6,9,8,7,4,5] and spiral([[1,2],[3,4],[5,6]])==[1,2,4,6,5,3] and spiral([])==[]"),
 ("edit_distance(a, b): Levenshtein distance", "assert edit_distance('kitten','sitting')==3 and edit_distance('','abc')==3 and edit_distance('x','x')==0"),
 ("group_anagrams(words): lists of anagrams, each list sorted, lists sorted by first word", "assert group_anagrams(['eat','tea','tan','ate','nat','bat'])==[['ate','eat','tea'],['bat'],['nat','tan']]"),
 ("evaluate(expr): value of an arithmetic string with + - * / ( ) and spaces, no eval or ast", "assert evaluate('2 + 3 * (4 - 1)')==11 and evaluate('10/4')==2.5 and evaluate('2*(3+(4-1))-5')==7")]
CONTRACT = os.environ.get("CONTRACT", "1") == "1"; RULES = "You are a careful Python programmer. Reply with one python code block and nothing else." + (" Use exactly the names in the request, for functions, classes and arguments. Deliver only what was asked: no example calls, no asserts and no tests in the code." if CONTRACT else "")
def code(i, repairs=int(os.environ.get("REPAIRS", "2"))):
    """Write it, run the tests, and if they fail send the error back. Returns right first time, right in the end, and the totals."""
    task, tests = CODE[i % len(CODE)]; msgs = [{"role": "system", "content": RULES}, {"role": "user", "content": f"Write {task}."}]; n = p = 0; secs = 0.0; first = None
    for k in range(repairs + 1):
        b = {"model": MODEL, "max_tokens": 4000, "messages": msgs, **({"reasoning_effort": EFFORT} if EFFORT != "none" else {})}; t = time.time()
        with ur.urlopen(ur.Request(URL + "/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=600) as r: d = json.load(r)
        secs += time.time() - t; o = d["choices"][0]["message"]["content"] or ""; n += d["usage"]["completion_tokens"]; p += d["usage"]["prompt_tokens"]; m = re.findall(r"```(?:python)?\n(.*?)```", o, re.S); f = os.path.join(tempfile.mkdtemp(), "t.py"); open(f, "w", encoding="utf-8").write((m[-1] if m else o) + "\n" + tests + "\nprint('GOOD')\n")
        try: x = subprocess.run([sys.executable, "-I", f], capture_output=True, text=True, timeout=10, cwd=os.path.dirname(f)); ok, err = "GOOD" in x.stdout, x.stderr.strip()[-700:]
        except subprocess.TimeoutExpired: ok, err = False, "it ran for 10 seconds without finishing"
        first = ok if first is None else first
        if ok: break
        msgs += [{"role": "assistant", "content": o}, {"role": "user", "content": f"The check failed:\n{err}\nFix it and send the whole code block again."}]
    return ok, n, p, secs, first
R0 = random.Random(5); LONG = "You are a careful assistant on a task board.\n" + "\n".join(f"Rule {i}: for cards about {R0.choice(['maps','news','feeds','builds','tests','docs'])}, check item {R0.randint(100,999)} before item {R0.randint(100,999)} and record the result in plain words." for i in range(330))
def agent(i):
    r = random.Random(1000 + i); rows = [(f"CARD-{r.randint(1000,9999)}", r.choice(["done", "blocked", "running"]), r.randint(10, 990)) for _ in range(40)]; pick = r.choice(rows); o, n, p, s = ask(LONG, "Board:\n" + "\n".join(f"{a} | {b} | {c} minutes" for a, b, c in rows) + f"\nHow many minutes has {pick[0]} taken, and what is its status? One short sentence.", 1500)
    want = [x for x in rows if x[0] == pick[0]]; return any(re.search(rf"(?<!\d){c}(?!\d)", o) and b in o.lower() for _, b, c in want), n, p, s, None
def run(job, level):
    t = time.time()
    with cf.ThreadPoolExecutor(level) as ex: x = list(ex.map(job, range(N)))
    w = time.time() - t; med = sorted(r[3] for r in x)[len(x) // 2]; return dict(first=sum(bool(r[4]) for r in x) if x[0][4] is not None else None, right=sum(r[0] for r in x), jobs=N, wall=round(w, 1), per_minute=round(60 * N / w, 1), typical=round(med, 1), total_tok_s=round(sum(r[1] for r in x) / w), each_tok_s=round(sum(r[1] for r in x) / sum(r[3] for r in x)), wrote=sum(r[1] for r in x) // N)
print(f"| {LABEL} | At once | Right first time | Right after check | Jobs a minute | Typical job | Tokens/s each | Tokens/s total |\n|---|---|---|---|---|---|---|---|")
for job, name in ((code, "code"), (agent, "agent")):
    job(999); base = None
    for l in LEVELS:
        x = run(job, l); base = base or x["per_minute"]; open(os.environ.get("OUT", "throughput.jsonl"), "a").write(json.dumps(dict(label=LABEL, kind=name, level=l, **x)) + "\n")
        print(f"| {name} | {l} | {str(x['first']) + '/' + str(x['jobs']) if x['first'] is not None else '-'} | {x['right']}/{x['jobs']} | {x['per_minute']} ({x['per_minute'] / base:.2f}x) | {x['typical']} s | {x['each_tok_s']} | {x['total_tok_s']} |", flush=True)
