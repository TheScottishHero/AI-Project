#!/usr/bin/env python3
"""Filter, sort, count or convert a data file exactly (json, jsonl, csv, or text with a pattern).
  rows feed.txt --regex '(?P<cve>CVE-\\S+) \\| (?P<vendor>\\w+) .* score (?P<score>[\\d.]+)' --where 'score>=7' --sort=-score --select cve,vendor,cvss=score --out high.json
  rows app.log --regex '(?P<level>ERROR|WARN|INFO) (?P<area>\\w+)' --where level=ERROR --where area=feed --count
  rows data.csv --group vendor --sum score --sort=-score --limit 5
  add --values id to save a plain list of one field instead of objects
--where uses = != > >= < <= or ~ (contains); repeat it for AND. --sort=-name is highest first. Prints how many lines did not match."""
import argparse, csv, json, re, sys

def num(v):
    if isinstance(v, str) and v.strip().lower() in ("true", "false"): return v.strip().lower() == "true"
    if isinstance(v, str) and re.fullmatch(r"\s*-?\d+(\.\d+)?\s*", v):
        f = float(v); return int(v) if "." not in v and (v.strip() == "0" or not v.strip().lstrip("-").startswith("0")) else f if "." in v else v
    return v
def get(row, path):
    for k in path.split("."):
        row = row.get(k) if isinstance(row, dict) else row[int(k)] if isinstance(row, list) and k.isdigit() and int(k) < len(row) else None
    return row
def test(row, cond):
    m = re.match(r"\s*([\w.\-]+)\s*(>=|<=|!=|==|=|>|<|~)\s*(.*?)\s*$", cond)
    if not m: sys.exit(f"error: bad --where {cond!r}")
    a, op, b = num(get(row, m[1])), m[2], num(m[3].strip("'\""))
    if op == "~": return str(b).lower() in str(a if a is not None else "").lower()
    same = str(a) == str(b) if isinstance(a, bool) or isinstance(b, bool) else a == b or str(a) == str(b)
    if op in ("=", "=="): return same
    if op == "!=": return not same
    if a is None: return False
    if type(a) is str or type(b) is str: a, b = str(a), str(b)
    return {">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]
def key(v): return (v is None, isinstance(v, str), v if v is not None else 0)
def load(p, regex, path):
    text = (sys.stdin if p == "-" else open(p, encoding="utf-8", errors="replace")).read(); missed = 0
    if regex:
        rx = re.compile(regex); rows = []
        if not rx.groupindex: sys.exit("error: --regex needs named groups like (?P<name>...)")
        for line in text.splitlines():
            m = rx.search(line)
            if m: rows.append({k: num(v) for k, v in m.groupdict().items()})
            elif line.strip(): missed += 1
        return rows, missed
    if p.endswith(".csv"): return [{k: num(v) for k, v in r.items()} for r in csv.DictReader(text.splitlines())], 0
    try: d = json.loads(text)
    except ValueError:
        try: d = [json.loads(l) for l in text.splitlines() if l.strip()]
        except ValueError: sys.exit("error: not json, jsonl or csv; use --regex for text files")
    if path: d = get(d, path)
    return (d if isinstance(d, list) else [d]), 0
def add_args(a):
    a.add_argument("--where", action="append", default=[]); a.add_argument("--sort"); a.add_argument("--select"); a.add_argument("--values"); a.add_argument("--group"); a.add_argument("--sum"); a.add_argument("--limit", type=int); a.add_argument("--count", action="store_true")
def pick(rows, o):
    names = {k for r in rows if isinstance(r, dict) for k in r}
    used = [re.split(r"\s*(?:>=|<=|!=|==|=|>|<|~)", w)[0].strip() for w in o.where] + [x for x in (o.values, o.group, o.sum, None if o.group else (o.sort or "").lstrip("-")) if x]
    bad = [u for u in used if rows and u.split(".")[0] not in names]
    if bad: sys.exit(f"error: no field {', '.join(bad)}; the fields are {', '.join(sorted(names))}")
    rows = [r for r in rows if all(test(r, w) for w in o.where)]
    if o.group:
        g = {}
        for r in rows:
            e = g.setdefault(get(r, o.group), {o.group: get(r, o.group), "count": 0}); e["count"] += 1
            if o.sum: e[o.sum] = round(e.get(o.sum, 0) + (num(get(r, o.sum)) or 0), 6)
        rows = sorted(g.values(), key=lambda r: key(r[o.group]))
    if o.sort: rows = sorted(rows, key=lambda r: key(num(get(r, o.sort.lstrip("-")))), reverse=o.sort.startswith("-"))
    if o.limit is not None: rows = rows[:o.limit]
    n = len(rows)
    if o.select:
        pairs = [(x.split("=", 1) if "=" in x else (x, x)) for x in o.select.split(",")]; rows = [{a.strip(): num(get(r, b.strip())) for a, b in pairs} for r in rows]
    if o.values: rows = [num(get(r, o.values)) for r in rows]
    return rows, n
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("file"); a.add_argument("--regex"); a.add_argument("--path"); add_args(a); a.add_argument("--out")
    o = a.parse_args(); rows, missed = load(o.file, o.regex, o.path); total = len(rows)
    rows, _ = pick(rows, o)
    note = f"matched {len(rows)} of {total} rows" + (f"; WARNING {missed} lines did not fit the pattern" if missed else "")
    if o.count: print(len(rows)); print(note, file=sys.stderr); return
    s = json.dumps(rows, indent=1, ensure_ascii=False)
    if o.out: open(o.out, "w", encoding="utf-8").write(s + "\n"); print(f"wrote {o.out}")
    print(s if len(s) < 6000 else s[:6000] + "\n... cut; use --out")
    print(note, file=sys.stderr)
if __name__ == "__main__": main()
