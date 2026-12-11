import importlib.util, sys, time
D = sys.argv[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
mods = [("old", load("o", D + "/tir_old.py")), ("step5", load("n5", D + "/tir_new.py")), ("step6", load("n6", D + "/tir_step6.py"))]
class Times:
    def safepoint(self, x): pass
def make(T, B):
    # B blocks in a chain; each defines 4 values, each used by the next instruction; one icall a block
    fn = T.Func("@f"); fn.ptypes = ["list[int]"]; t = 0
    for b in range(B):
        blk = T.Block(f"b{b}")
        prev = "%a0"
        for _ in range(4):
            i = T.Inst("icall" if _ == 1 else "op"); i.res = [f"%t{t}"]; i.args = [T.Operand("list[int]", prev)]; i.t = "list[int]"
            prev = f"%t{t}"; t += 1; blk.code.append(i)
        e = T.Inst("br"); e.targets = [f"b{b + 1}"] if b + 1 < B else []; blk.code.append(e); fn.blocks.append(blk)
    return fn, t
for B in (2500, 5000, 10000):
    row = []
    res = {}
    for name, T in mods:
        fn, t = make(T, B)
        labels = {b.label: k for k, b in enumerate(fn.blocks)}
        locals_ = {"%a0": 0}; locals_.update({f"%t{k}": k + 1 for k in range(t)})
        types = [T.I32] * (t + 1)
        s = time.perf_counter(); rc = T.register_colors(fn, labels, locals_, types); c = time.perf_counter() - s
        e = object.__new__(T.Emitter); e.guest_roots = True; e.collecting = {fn.name}; e.times = Times(); e.fn = fn
        e.bindex = labels; e.fnindex = {}; e.rooted = set()
        s = time.perf_counter(); e.spill_sets(fn); sp = time.perf_counter() - s
        res[name] = (rc, [[i.keep for i in b.code] for b in fn.blocks])
        row.append(f"{name}: colors {c:.2f}s spill_sets {sp:.2f}s")
    assert res["old"] == res["step5"] == res["step6"]
    print(f"blocks={B} values={4 * B}: " + "; ".join(row), flush=True)
