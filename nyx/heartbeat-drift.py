import json, sys
def load(s):
    try: return json.loads(s)
    except Exception: return None
a, b = load(sys.argv[1]), load(sys.argv[2])
if not a or not b:
    print(1); raise SystemExit
def collat(rec):
    v = rec.get("usdc_ext") or []
    w = rec.get("usdt_ext") or []
    return (v[:2] if isinstance(v, list) else [], w[:2] if isinstance(w, list) else [])
def lp(rec, k):
    v = rec.get(k)
    if isinstance(v, list): v = v[0]
    try: return int(v)
    except Exception: return None
struct = (a.get("swap_open_paused") != b.get("swap_open_paused")
          or a.get("usdc_provide_paused") != b.get("usdc_provide_paused")
          or collat(a) != collat(b))
big = False
for k in ("weeth_lp", "steth_lp"):
    x, y = lp(a, k), lp(b, k)
    if x and y and abs(y - x) * 100 > abs(x):
        big = True
print(1 if (struct or big) else 0)
