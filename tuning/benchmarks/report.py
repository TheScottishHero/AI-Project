"""report.py FILE.jsonl...   Tables from compare.py results: accuracy, time, tokens, speed, power and cost."""
import collections, json, math, os, sys
PENCE = float(os.environ.get("PENCE_PER_KWH", "26.32"))   # Ofgem price cap, October to December 2026
CLOUD = {"Haiku 5.5": (0.10, 0.01, 0.50), "Sonnet 5.6": (2.0, 0.10, 10.0), "Opus 5.6": (4.0, 0.20, 20.0)}   # dollars per million tokens: new input, cached input, output
R = collections.defaultdict(list)
for f in sys.argv[1:]:
    for l in open(f, encoding="utf-8"): r = json.loads(l); R[r["profile"]].append(r)
NAME = {"stock": "Stock", "stock-code": "Stock + code mode", "tuned": "Tuned", "tuned-code": "Tuned + code mode"}
def label(p): a, b = p.split("-", 1); return ("9B (Mac)" if "9" in a else "Qwen4 (PC)"), NAME.get(b, b)
avg = lambda x, k: sum(r[k] or 0 for r in x) / len(x); med = lambda v: sorted(v)[len(v) // 2]; new = lambda r: r["kind"].startswith("new:")
def low(k, n):   # lower end of the 95% range for a score
    z = 1.96; p = k / n; return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
print("| Model | Setup | Right | Prepared kinds | New kinds | Average time | Typical | Slowest | Model calls |\n|---|---|---|---|---|---|---|---|---|")
for p, x in R.items():
    a, b = [r for r in x if not new(r)], [r for r in x if new(r)]; k = sum(r["ok"] for r in x)
    print(f"| {label(p)[0]} | {label(p)[1]} | {k} of {len(x)} ({100 * k / len(x):.0f}%, at least {100 * low(k, len(x)):.0f}%) | {sum(r['ok'] for r in a)} of {len(a)} | {sum(r['ok'] for r in b)} of {len(b)} | {avg(x, 'sec'):.1f} s | {med([r['sec'] for r in x])} s | {max(r['sec'] for r in x):.0f} s | {avg(x, 'calls'):.1f} |")
print("\n| Model | Setup | Tokens read | of which new | Tokens written | Model time | Written per second | Power | Electricity per 1,000 questions | " + " | ".join(f"Same tokens on {c}, per 1,000" for c in CLOUD) + " |\n|" + "---|" * (9 + len(CLOUD)))
for p, x in R.items():
    w = [r["watts"] for r in x if r["watts"]]; W = sum(w) / len(w) if w else 0; kwh = W * avg(x, "sec") * 1000 / 3.6e6; m = max(1e-9, avg(x, "model_sec")); T = (avg(x, "new"), avg(x, "read") - avg(x, "new"), avg(x, "wrote"))
    cost = [(T[0] * i + T[1] * c + T[2] * o) / 1e6 * 1000 for i, c, o in CLOUD.values()]
    print(f"| {label(p)[0]} | {label(p)[1]} | {avg(x, 'read'):,.0f} | {T[0]:,.0f} | {T[2]:,.0f} | {m:.1f} s | {avg(x, 'wrote') / m:.0f} | {W:.0f} W | {kwh * PENCE:.1f}p | " + " | ".join(f"${c:.2f}" for c in cost) + " |")
K = list(dict.fromkeys(r["kind"] for x in R.values() for r in x)); print("\n| Question | " + " | ".join(" ".join(label(p)) for p in R) + " |\n|" + "---|" * (len(R) + 1))
for k in K: print(f"| {k} | " + " | ".join((lambda y: f"{sum(r['ok'] for r in y)}/{len(y)}, {avg(y, 'sec'):.0f} s" if y else "")([r for r in x if r["kind"] == k]) for x in R.values()) + " |")
print(f"\nRequests that Hermes dropped before any model saw them, and were asked again: " + ", ".join(f"{' '.join(label(p))} {sum(r.get('dropped', False) for r in x)}" for p, x in R.items()))
