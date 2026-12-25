#!/usr/bin/env python3
"""Install codemode into Hermes.
  python3 install.py                     main profile only
  python3 install.py --all               main profile and every other profile
  python3 install.py --profile NAME      one profile (repeat for more)
Add --small-model for profiles that run a small model (about 14B or less): it turns off Hermes' tool search there, so the model sees
how to use its tools. It makes each chat a few thousand tokens longer, so leave it off for bigger models.
Needs Deno (https://deno.com) and Hermes Agent. Safe to run again to update."""
import glob, json, os, re, shutil, subprocess, sys
WIN = os.name == "nt"; HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get("HERMES_HOME_DIR") or (os.path.join(os.environ["LOCALAPPDATA"], "hermes") if WIN else os.path.expanduser("~/.hermes"))
def main():
    a = sys.argv[1:]
    if "-h" in a or "--help" in a: print(__doc__); return
    if not os.path.isdir(HOME): sys.exit(f"Hermes is not at {HOME}. Install Hermes Agent first, or set HERMES_HOME_DIR.")
    winget = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", "/x"), "Microsoft", "WinGet", "Packages", "DenoLand*", "deno.exe"))
    if not (shutil.which("deno") or os.path.exists("/opt/homebrew/bin/deno") or os.path.exists(os.path.expanduser("~/.deno/bin/deno" + (".exe" if WIN else ""))) or winget): sys.exit("Deno is missing. Windows: winget install DenoLand.Deno   Mac: brew install deno   Others: https://deno.com")
    hermes = shutil.which("hermes") or next((p for p in (os.path.join(HOME, "bin", "hermes.exe"), os.path.expanduser("~/.local/bin/hermes")) if os.path.exists(p)), None)
    if not hermes: sys.exit("cannot find the hermes command")
    names = ([] if "--profile" in a and "--all" not in a else [None]) + (sorted(os.listdir(os.path.join(HOME, "profiles"))) if "--all" in a and os.path.isdir(os.path.join(HOME, "profiles")) else [a[i + 1] for i, x in enumerate(a) if x == "--profile"])
    for n in names:
        d = os.path.join(HOME, "profiles", n) if n else HOME
        if not os.path.exists(os.path.join(d, "config.yaml")): 
            if n and "--all" not in a: print(f"{n}: no such profile")
            continue
        t = os.path.join(d, "plugins", "codemode"); src = os.path.join(HERE, "plugin", "codemode")
        mine = {f: open(f, "rb").read() for sub in ("codemode_scripts", "codemode_connectors") for f in glob.glob(os.path.join(t, sub, "*.*")) if not os.path.exists(os.path.join(src, sub, os.path.basename(f)))}   # your own additions are kept
        shutil.rmtree(t, ignore_errors=True); shutil.copytree(src, t, ignore=shutil.ignore_patterns("__pycache__", "config.json"))
        for f, b in mine.items(): open(f, "wb").write(b)
        c = os.path.join(d, "config.yaml"); s = open(c, encoding="utf-8").read()
        if "--small-model" in a and "tool_search:" not in "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#")):
            shutil.copy2(c, c + ".bak-toolsearch"); m = re.search(r"(?m)^tools:[ \t]*\n", s); add = "  tool_search:   # codemode: let the model see its tools directly\n    enabled: \"off\"\n"
            open(c, "w", encoding="utf-8").write(s[:m.end()] + add + s[m.end():] if m else s.rstrip("\n") + "\n\ntools:\n" + add)
        old = re.search(r"(?m)^\s+- [\"']?codemode[\"']?\s*$", open(c, encoding="utf-8").read()); note = ""
        for act in (("disable", "enable") if old else ("enable",)):   # off and on again makes a running Hermes load the new version
            try: r = subprocess.run([hermes, *(["-p", n] if n else []), "plugins", act, "codemode"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60); note = "" if r.returncode == 0 else (r.stderr or r.stdout)[-160:]
            except subprocess.TimeoutExpired: note = f"'hermes plugins {act}' took too long"
        print(f"{n or 'main profile'}: {'ready' if not note else 'copied, but not switched on: ' + note}")
    c = os.path.join(HOME, "codemode", "config.json"); os.makedirs(os.path.dirname(c), exist_ok=True)
    if not os.path.exists(c): shutil.copyfile(os.path.join(HERE, "plugin", "codemode", "config.example.json"), c); print(f"created {c}: put your own model address in it")
    for f in ("make_cards.py",): os.makedirs(os.path.join(HOME, "scripts"), exist_ok=True); shutil.copyfile(os.path.join(HERE, "board", f), os.path.join(HOME, "scripts", f))
    print("done. Test it: python3 plugin/codemode/codemode_test.py")
if __name__ == "__main__": main()
