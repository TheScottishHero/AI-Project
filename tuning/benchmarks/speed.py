"""speed.py URL MODEL   Tokens a second for chat and code, and how long a 35,000-token prompt takes before the first word.
If the server wants a key, put it in the environment variable MODEL_KEY. Example: speed.py http://127.0.0.1:8080/v1 my-model"""
import json, sys, time, urllib.request, statistics as S, os
base, model = sys.argv[1], sys.argv[2]; key = os.environ.get("MODEL_KEY", "")
def go(prompt, n):
    b = dict(model=model, messages=[dict(role="user", content=prompt)], max_tokens=n, stream=True, stream_options=dict(include_usage=True), temperature=0.6); b["chat_template_kwargs"] = dict(enable_thinking=False); b["reasoning_effort"] = os.environ.get("EFFORT", "low")
    t = time.time(); first = last = None; u = {}
    for l in urllib.request.urlopen(urllib.request.Request(base + "/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + (key or "x")}), timeout=300):
        l = l.decode().strip()
        if not l.startswith("data:") or l.endswith("[DONE]"): continue
        d = json.loads(l[5:]); u = d.get("usage") or u
        if any(c.get("delta", {}).get(k) for c in d.get("choices", []) for k in ("content", "reasoning_content", "reasoning")): last = time.time(); first = first or last
    return dict(first=round(first - t, 2), out=u.get("completion_tokens"), read=u.get("prompt_tokens"), tps=round((u.get("completion_tokens", 0) - 1) / max(last - first, .001), 1))
go("Say hi.", 10); R = [("chat", "Explain in about 400 words how a kettle knows when to switch off."), ("chat", "Tell a 400 word story about a lighthouse keeper."), ("chat", "Describe in about 400 words how bread rises."), ("code", "Write a complete Python class for a bank account with deposits, withdrawals, interest, history and tests."), ("code", "Write a complete Python snake game using curses, with comments."), ("code", "Write a Python script that reads a CSV and prints totals per category, with tests.")]
for kind in ("chat", "code"): x = [go(p, 700) for k, p in R if k == kind]; print(kind, "tokens a second:", [r["tps"] for r in x], "middle", S.median(r["tps"] for r in x), "| first word", [r["first"] for r in x], flush=True)
long = " ".join(f"Item {i}: the {('red','blue','green','grey')[i % 4]} box number {i * 7 % 1000} went to shelf {i % 53}." for i in range(1, 1700)); r = go(long + "\n\nWhich shelf did item 1200 go to? Reply with the number only.", 20); print("long read:", r["read"], "tokens, first word after", r["first"], "s =", round(r["read"] / r["first"]), "tokens read a second")
