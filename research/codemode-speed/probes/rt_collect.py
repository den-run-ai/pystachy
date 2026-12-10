# Read-only probe: which runtime imports an emitted module calls, and whether runtime.wasm's
# own analysis (wasm/spill_roots.returning_collectors) says each may collect and then return.
import sys, collections
sys.dont_write_bytecode = True
REPO = "/home/user/pystachy-main"
sys.path.insert(0, REPO)
from src.pystachy_compiler.specs import RUNTIME
from src.pystachy_compiler.utils import rtsym
from wasm.spill_roots import returning_collectors
from wasm.tir_wasm import RETURNS_UNCOLLECTED, INLINE_RT, INLINE_RECURSION
from wasm.wasi_abi import LIBC_WRAPPERS
sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])

def uleb(b, i):
    r = 0; s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7F) << s; s += 7
        if c < 0x80: return r, i




collects = returning_collectors(open(REPO + "/build/wasm/runtime.wasm", "rb").read())
listed = set()
for key in RETURNS_UNCOLLECTED:
    sym = rtsym(key) if key in RUNTIME else ""
    listed.add(LIBC_WRAPPERS.get(sym, sym))
allsyms = {}
for key in RUNTIME:
    sym = rtsym(key); allsyms[LIBC_WRAPPERS.get(sym, sym)] = key
n_all = len(allsyms); n_prov = sum(1 for s in allsyms if s in collects and not collects[s])
print(f"RUNTIME entries {len(RUNTIME)} ({n_all} symbols); hand list {len(RETURNS_UNCOLLECTED)}; "
      f"runtime.wasm names {sum(1 for s in allsyms if s in collects)} of them, of which the analysis proves "
      f"{n_prov} never collect-and-return")
import json
counts = json.load(open(sys.argv[1]))
tot = sum(counts.values())
cls = collections.Counter(); by = collections.defaultdict(list)
for sym, c in counts.items():
    s = LIBC_WRAPPERS.get(sym, sym)
    if s in listed: k = "listed"
    elif s not in collects: k = "unknown"
    elif collects[s]: k = "collects"
    else: k = "provable-not-listed"
    cls[k] += c; by[k].append((c, sym))
print(f"runtime call sites {tot}: " + ", ".join(f"{k} {v} ({100*v/tot:.1f}%)" for k, v in cls.most_common()))
for k in by:
    print(" ", k, sorted(by[k], reverse=True)[:22])
