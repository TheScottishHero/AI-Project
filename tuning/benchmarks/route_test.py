"""route_test.py SEEDS   Test the code-first route with no model at all: question -> script -> answer, against independent answers.
Then trick questions that it must leave to the model."""
import concurrent.futures as cf, collections, importlib.util, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(H, "..", "..", "code-mode", "plugin", "codemode"); sys.path.insert(0, H); import compare
sp = importlib.util.spec_from_file_location("cmplug", os.path.join(P, "__init__.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); cli, router = m._tools(); V, PR = m._vendors(), m._products(); route = lambda q: router.route(q, lambda: V, lambda: PR)
def one(x):
    kind, q, want = x; h = route(q)
    if not h: return kind, None, q, ""
    r = subprocess.run([sys.executable, os.path.join(P, "codemode.py"), "run", h[0], "--input", json.dumps(h[1])], capture_output=True, text=True, encoding="utf-8")
    try: a = json.loads(re.sub(r"\n+\[run [^\n]*\]\s*$", "", r.stdout)).get("answer", "")
    except ValueError: a = ""
    try: w = want()
    except Exception as e: return kind, "skip", q, type(e).__name__
    return kind, all(re.search(z, a, re.I) for z in w), q, f"{h} -> {a[:200] or r.stdout[-200:]} want {w}"
seeds = range(*map(int, sys.argv[1].split("-"))) if "-" in sys.argv[1] else [int(x) for x in sys.argv[1].split(",")]
J = list({q: (k, q, w) for s in seeds for k, q, w in compare.questions(s) + compare.unseen(s)}.values()); C = collections.Counter(); K = collections.defaultdict(collections.Counter)
with cf.ThreadPoolExecutor(3) as ex:
    for kind, ok, q, info in ex.map(one, J):
        C[ok] += 1; K[kind][ok] += 1
        if ok is not True: print({None: "LEFT TO MODEL", "skip": "source failed", False: "WRONG"}[ok], "|", kind, "|", q[:120], "|", info[:420])
print(f"{len(J)} different questions: {C[True]} right, {C[False]} wrong, {C[None]} left to the model, {C['skip']} skipped")
TRICKS = """Write a script that counts CISA known exploited vulnerabilities
How many known exploited vulnerabilities were added between March and May 2025?
What percentage of KEV entries are Microsoft?
How many Acmesoft vulnerabilities are on the CISA known exploited list?
Which vendor has the fewest vulnerabilities on the KEV list?
What is the average EPSS of the vulnerabilities added to KEV in the last 30 days?
How many known exploited vulnerabilities were added before 2023?
How long after disclosure was CVE-2021-28310 patched?
Explain CVE-2021-44228 to a manager
Fix the bug in T1059 parser
How many stable releases has jqlang/jq published on GitHub since March?
Which of these npm packages is best: react, vue, zod?
How many versions of Python are still supported?
What is the oldest supported version of our app?
Which domain is better: bbc.co.uk or github.com?
Does our support team work on Python 3.12?
What is the latest news about react?
How many entries on the known exploited list are for the product Windows?
What is the EPSS percentile of CVE-2021-44228?
Who discovered CVE-2021-44228?
In which month of 2024 were the most vulnerabilities added to the known exploited list?
Draft an email saying Windows 10 support has ended
Is it going to rain?
How are you today?
What is the capital of France?
Can you check the server at 192.168.1.1?
Refactor src/app.py to use version 2.0 of the API
What is the latest version of our app?
Compare react and vue
How do I convert dollars to pounds in Python?
Summarise the known exploited list for the last 30 days
How many vulnerabilities were added to KEV in the last few days?""".splitlines()
bad = [(q, route(q)) for q in TRICKS if route(q)]; print(f"tricks: {len(TRICKS) - len(bad)} of {len(TRICKS)} left to the model"); [print("  TOOK", b) for b in bad]
SAME = {"kev-query": ["how many bugs did cisa add to the known exploited list in the past two weeks?", "How many Cisco CVEs are on the KEV list?", "Who had the most KEV entries last month, by vendor?"], "support-check": ["Is Windows 10 still supported?", "when does Node.js 20 go end of life?", "Is Ubuntu 22.04 out of support yet?"], "cve-brief": ["Is CVE-2024-3094 being exploited?", "cvss for cve-2021-44228"], "latest-version": ["What's the newest version of react on npm?", "latest version of the pypi package flask"], "domain-check": ["When was openai.com registered?", "Does hsbc.co.uk have a DMARC policy?"], "ip-check": ["Who owns 1.1.1.1?"], "exchange-rate": ["How much is 50 pounds in dollars?", "What is the exchange rate from GBP to EUR?"], "github-latest": ["Show me the last 5 commits in denoland/deno on GitHub"], "service-status": ["Is GitHub down?", "Is Claude having problems right now?"], "weather": ["What's the weather in Paris?"], "attack-technique": ["What is T1486 in MITRE ATT&CK?"], "package-check": ["Is lodash 4.17.15 on npm vulnerable?"]}
miss = [(k, q, route(q)) for k, Q in SAME.items() for q in Q if (route(q) or [None])[0] != k]; n = sum(map(len, SAME.values())); print(f"other wordings: {n - len(miss)} of {n} recognised"); [print("  MISSED", x) for x in miss]
F = [("There are 39, none tied to ransomware.", "39 vulnerabilities were added in the last 10 days (since 2026-12-13). 0 of them are tied to ransomware.", True), ("There were 50 added.", "39 vulnerabilities were added in the last 10 days.", False), ("It was added on November 3, 2021 and due November 17, 2021.", "added to the CISA list on 2021-11-03, fix due by 2021-11-17", True), ("It was added on November 5, 2021.", "added to the CISA list on 2021-11-03, fix due by 2021-11-17", False), ("I cannot tell.", "example.com: registered 1995-08-14", False), ("Support ends in October 2028.", "still supported, until 2028-10-31.", True), ("1 GBP is 1.28 USD.", "1 GBP = 1.28 USD (rate 1.2786)", True), ("EPSS is about 99.8%.", "EPSS 0.99844.", True), ("Command and Scripting Interpreter", 'T1059 is "Command and Scripting Interpreter" (execution).', True)]
bad = [x for x in F if router.agrees(x[0], x[1], "q") != x[2]]; print(f"reply check: {len(F) - len(bad)} of {len(F)}"); [print("  BAD", b) for b in bad]
