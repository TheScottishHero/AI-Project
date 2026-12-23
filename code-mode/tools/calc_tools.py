#!/usr/bin/env python3
"""Exact maths for agents. Run this instead of working it out in the model.
  calc_tools.py time 14:20 95 12            -> 16:07 (adds minutes, +Nd if past midnight)
  calc_tools.py contrast '#777777' '#FFFFFF' -> WCAG ratio and AA/AAA result
  calc_tools.py topo '{"a":["b"],"b":[]}'    -> prerequisites first; exit 1 on a cycle
  calc_tools.py median 3 9 1 7 5 8           -> 6
"""
import json, statistics, sys

def time_add(start, minutes):
    h, m = map(int, start.split(":"))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError("time must be HH:MM")
    days, t = divmod(h * 60 + m + sum(minutes), 1440)
    return f"{t // 60:02d}:{t % 60:02d}" + (f" ({days:+d}d)" if days else "")

def contrast(fg, bg):
    def lum(c):
        c = c.lstrip("#")
        if len(c) == 3:
            c = "".join(x * 2 for x in c)
        if len(c) != 6:
            raise ValueError("colour must be #RGB or #RRGGBB")
        v = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    r = (a + 0.05) / (b + 0.05)
    ok = lambda n: "pass" if r >= n else "fail"
    return f"{r:.2f}:1 AA-normal={ok(4.5)} AA-large={ok(3)} AAA-normal={ok(7)}"

def topo(graph):
    order, state = [], {}
    def visit(n):
        if state.get(n) == 1:
            raise ValueError(f"cycle at {n}")
        if n in state:
            return
        state[n] = 1
        for p in graph.get(n, []):
            visit(p)
        state[n] = 2
        order.append(n)
    for n in graph:
        visit(n)
    return " ".join(map(str, order))

def main(a):
    try:
        if a[0] == "time": print(time_add(a[1], [int(x) for x in a[2:]]))
        elif a[0] == "contrast": print(contrast(a[1], a[2]))
        elif a[0] == "topo": print(topo(json.loads(a[1])))
        elif a[0] == "median": print(f"{statistics.median(float(x) for x in a[1:]):g}")
        else: raise IndexError
    except IndexError:
        print(__doc__); return 2
    except ValueError as e:
        print(f"error: {e}"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
