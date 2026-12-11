import concurrent.futures, glob, os, re, subprocess, sys
tree, old, here = sys.argv[1], sys.argv[2], os.path.dirname(os.path.abspath(__file__))
progs = sorted(glob.glob(os.path.join(tree, "tests/programs/*/*.py")))
dyn = [p for p in progs if "pystachy: dynamic-any" in open(p, encoding="latin-1").read()]
named = [p for p in progs if re.search(r"ident|numeric|scalar|proof", os.path.basename(p))]
pick = sorted(set(dyn[::3]) | set(named[::2]))
def one(p):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYSTACHY_", "WASM_"))}
    path = p[:-3] + ".path"
    if os.path.exists(path):
        env["PYSTACHY_PATH"] = ":".join(os.path.join(tree, d) for d in open(path).read().strip().split(":"))
    try:
        r = subprocess.run([sys.executable, os.path.join(here, "nproof_diff.py"), tree, old, p], env=env, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return p, "TIMEOUT", ""
    return p, r.stdout, r.stderr
tot = {"programs": 0, "calls": 0, "differ": 0, "proved": 0, "global_hits": 0, "noresult": 0}
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    for p, out, err in pool.map(one, pick):
        tot["programs"] += 1
        m = re.search(r"RESULT .* (\S+) (\{.*\})", out)
        if "DIFFER" in out: print(out)
        if not m:
            tot["noresult"] += 1; continue
        st = eval(m.group(2))
        for k in ("calls", "differ", "proved", "global_hits"): tot[k] += st[k]
print(tot)
