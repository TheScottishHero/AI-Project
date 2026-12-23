#!/usr/bin/env python3
"""Read a JSON API in one go (GET only) and filter it. Gets every page, retries temporary errors, and saves nothing if any page fails.
  api_get 'https://host/items?page=1' --where 'score>=7' --where active=true --values id --out ids.json     all pages, then a plain list of ids
  api_get 'https://host/items?page=1' --where 'score>=7' --sort=-score --select id,name --out top.json      all pages, then chosen fields
  api_get https://host/items --out items.json                         one URL
  api_get 'https://host/items?page={page}' --items data --out all.json     numbered pages until one is empty
  api_get https://host/items --items data --next next --out all.json       follow a next link
  api_get 'https://host/item/{id}' --ids 4,8,15 --out many.json            one call per id, in parallel
Then filter the file with rows. For a key, name an environment variable: --bearer-env NAME. Never type a key into a command."""
import argparse, os.path, re, concurrent.futures as cf, json, os, sys, time, urllib.error, urllib.parse as up, urllib.request as ur
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rows as R
class Safe(ur.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, h, new):
        r = super().redirect_request(req, fp, code, msg, h, new)
        if r and up.urlsplit(new).netloc != up.urlsplit(req.full_url).netloc:
            for k in list(r.headers): 
                if k.lower() in ("authorization",): del r.headers[k]
        return r
OPEN = ur.build_opener(Safe)
def fetch(url, hdr, tries=4):
    u = up.urlsplit(url)
    if u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1")): raise ValueError("only https, or http on this machine")
    for i in range(tries):
        try:
            with OPEN.open(ur.Request(url, headers={"Accept": "application/json", "User-Agent": "api-get/1.0", **hdr}), timeout=30) as r: return json.loads(r.read(50_000_000))
        except urllib.error.HTTPError as e:
            if e.code not in (408, 429, 500, 502, 503, 504) or i == tries - 1: raise RuntimeError(f"HTTP {e.code}")
            ra = e.headers.get("Retry-After", ""); time.sleep(min(int(ra), 30) if ra.isdigit() else 0.5 * 2 ** i)
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1: raise RuntimeError(f"connection failed: {getattr(e, 'reason', e)}")
            time.sleep(0.5 * 2 ** i)
def dig(d, path):
    for k in (path or "").split("."):
        if k: d = d.get(k) if isinstance(d, dict) else None
    return d
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("url"); a.add_argument("--items"); a.add_argument("--next"); a.add_argument("--ids"); a.add_argument("--bearer-env"); a.add_argument("--start", type=int, default=1); a.add_argument("--max-pages", type=int, default=200); a.add_argument("--workers", type=int, default=6); a.add_argument("--out", required=True); R.add_args(a)
    o = a.parse_args(); hdr = {}
    if "{" not in o.url and not o.next and not o.ids: o.url, k = re.subn(r"([?&]page=)(\d+)", r"\g<1>{page}", o.url); m = 1 if k else 0
    if o.bearer_env:
        if not os.environ.get(o.bearer_env): sys.exit(f"error: environment variable {o.bearer_env} is not set")
        hdr["Authorization"] = "Bearer " + os.environ[o.bearer_env]
    out, errs, calls, full = [], [], 0, True
    try:
        if o.ids:
            ids = [x.strip() for x in o.ids.split(",") if x.strip()]; calls = len(ids)
            def one(i):
                try: return dig(fetch(o.url.replace("{id}", up.quote(i, safe="")), hdr), o.items)
                except Exception as e: errs.append(f"{i}: {e}")
            with cf.ThreadPoolExecutor(max(1, min(o.workers, 10))) as ex: out = [x for x in ex.map(one, ids) if x is not None]
        else:
            url, page, paged = o.url, o.start, "{page}" in o.url; full = False
            while calls < o.max_pages:
                d = fetch(url.replace("{page}", str(page)), hdr); calls += 1
                if o.items is None and isinstance(d, dict):
                    lists = [k for k, v in d.items() if isinstance(v, list)]; o.items = lists[0] if len(lists) == 1 else None
                it = dig(d, o.items)
                if it is None: sys.exit(f"error: no '{o.items}' in the reply; its keys are {list(d)[:12] if isinstance(d, dict) else type(d).__name__}")
                if not paged and not o.next:
                    out = it; full = True; break
                out += it if isinstance(it, list) else [it]; page += 1
                if paged and not it: full = True; break
                if o.next:
                    n = dig(d, o.next)
                    if not n: full = True; break
                    new = up.urljoin(url, str(n))
                    if up.urlsplit(new).netloc != up.urlsplit(o.url).netloc: sys.exit("error: next link goes to another host; stopped")
                    url = new
    except (RuntimeError, ValueError) as e: sys.exit(f"error: {e} (after {calls} calls; nothing saved)")
    total = len(out) if isinstance(out, list) else 1
    if isinstance(out, list) and (o.where or o.sort or o.select or o.values or o.group or o.limit or o.count):
        out, k = R.pick(out, o); print(f"read {total} items, {k} match")
    json.dump(out, open(o.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    n = len(out) if isinstance(out, list) else 1; f = out[0] if isinstance(out, list) and out else out
    print(f"saved {n} items to {o.out} from {calls} calls" + (f". Every page is included; do not fetch more pages." if full and not o.ids else "" if full else "; STOPPED at --max-pages, more data exists"))
    if not (o.where or o.values or o.select or o.group): print(f"To filter it, run: rows {o.out} --where 'field>=value' --values id --out result.json"); print("result:", json.dumps(out, ensure_ascii=False)) if len(json.dumps(out)) < 1500 else print("first item:", json.dumps(f, ensure_ascii=False)[:400])
    if errs: print(f"FAILED {len(errs)}: " + "; ".join(errs[:10])); sys.exit(1)
if __name__ == "__main__": main()
