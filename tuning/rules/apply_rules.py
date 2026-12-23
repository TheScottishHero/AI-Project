#!/usr/bin/env python3
"""Put the small-model rules into every Hermes profile whose main model is the small one, and take them out of any that moved off it.
  SMALL_MODEL=name-your-server-uses python3 apply_rules.py
Every file it changes is copied first (.bak-smallrules, .bak-toolsearch). Safe to run again."""
import glob, os, re, shutil
MODEL = os.environ.get("SMALL_MODEL", "qwen3.5:9b")   # the name your server gives the model
R = os.path.join(os.environ["LOCALAPPDATA"], "hermes") if os.name == "nt" else os.path.expanduser("~/.hermes"); B, E = "<!-- small model rules: start -->", "<!-- small model rules: end -->"
rules = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "small-model-rules.md"), encoding="utf-8").read().strip()
for cfg in [R + "/config.yaml"] + sorted(glob.glob(R + "/profiles/*/config.yaml")):
    soul = os.path.dirname(cfg) + "/SOUL.md"
    if not os.path.exists(soul): continue
    m = re.search(r"(?ms)^model:.*?(?=^[A-Za-z_]\w*:|\Z)", open(cfg, encoding="utf-8").read())
    uses = bool(m and re.search(r"(?m)^\s+default:\s*[\"']?" + re.escape(MODEL), m.group(0)))
    old = open(soul, encoding="utf-8").read(); t = re.sub(r"\n*" + re.escape(B) + r".*?" + re.escape(E) + r"\n*", "\n", old, flags=re.S)
    if uses:
        t = re.sub(r"\n+Exact maths rule:.*?median 4 8 6\n", "\n", t, flags=re.S).rstrip() + f"\n\n{B}\n{rules}\n{E}\n"
    elif t == old.rstrip("\n") + "\n" or B not in old: continue
    if uses:   # Hermes hides plugin tools behind a search step; small models then call them blind, so keep every tool visible
        c = open(cfg, encoding="utf-8").read()
        if "tool_search:" not in c:
            shutil.copy2(cfg, cfg + ".bak-toolsearch"); k = re.search(r"(?m)^tools:[ \t]*\n", c)
            c = c[:k.end()] + "  tool_search:\n    enabled: \"off\"\n" + c[k.end():] if k else c.rstrip("\n") + "\n\ntools:\n  tool_search:   # small model: show every tool with its instructions\n    enabled: \"off\"\n"
            open(cfg, "w", encoding="utf-8").write(c)
    if t != old:
        shutil.copy2(soul, soul + ".bak-smallrules"); open(soul, "w", encoding="utf-8").write(t)
    print(os.path.basename(os.path.dirname(cfg)), "rules on" if uses else "rules removed")
