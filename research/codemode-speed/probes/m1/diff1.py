import importlib.util, random, sys, copy
D = sys.argv[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
O = load("tir_old", D + "/tir_old.py")
N = load("tir_new", D + "/" + sys.argv[2])

def make(T, rng, ssa, big):
    fn = T.Func("@f")
    count = rng.randint(1, 10)
    labels = {f"b{b}": b for b in range(count)}
    nt = rng.randint(0, 200 if big else 40)
    names = [f"%t{k}" for k in range(nt)] + ["%a0", "%x", "%t9x", "%y"]
    rng.shuffle(names)
    # leave unnamed scratch locals between
    idx = sorted(rng.sample(range(len(names) + 5), len(names)))
    locals_ = {name: idx[k] for k, name in enumerate(names)}
    types = [rng.choice([T.I32, T.I64, T.F64]) for _ in range(len(names) + 5)]
    fn.slots = {"%x": "int"}
    if rng.random() < 0.3 and nt:
        fn.slots[f"%t{rng.randrange(nt)}"] = "int"
    fn.cold = {"k": f"b{rng.randrange(count)}", "m": f"b{rng.randrange(count)}"}
    free = [n for n in names]
    rng.shuffle(free)
    def res():
        if ssa:
            return free.pop() if free else None
        return rng.choice(names)
    for b in range(count):
        block = T.Block(f"b{b}")
        for _ in range(rng.randint(0, 3)):
            phi = T.Inst("phi")
            r = res()
            if r is None: break
            phi.res = [r]
            phi.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(1, 3))]
            phi.args = [T.Operand("int", rng.choice(names + ["7"])) for _ in phi.targets]
            block.code.append(phi)
        for _ in range(rng.randint(0, 8)):
            inst = T.Inst(rng.choice(["check", "op", "op", "op", "store", "landing", "vtuple.make"]))
            inst.res = [r for r in (res() for _ in range(rng.randint(0, 3))) if r is not None]
            inst.args = [T.Operand("int", rng.choice(names + ["7"])) for _ in range(rng.randint(0, 4))]
            if inst.op == "check":
                inst.fields = rng.choice([{"key": "k"}, {"message": "m"}, {"key": "", "message": "m"}])
            block.code.append(inst)
        end = T.Inst("br")
        end.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(0, 3))]
        block.code.append(end)
        fn.blocks.append(block)
    return fn, labels, locals_, types

bad = 0
for seed in range(6000):
    for ssa in (False, True):
        args = []
        for T in (O, N):
            rng = random.Random(seed)
            args.append(make(T, rng, ssa, seed % 7 == 0))
        (fo, lo, loc, ty), (fn, ln, locn, tyn) = args
        assert loc == locn and ty == tyn
        if seed % 5 == 0:
            N.LIVE_ROW_WORDS = 0
        else:
            N.LIVE_ROW_WORDS = 1 << 18
        ro = O.register_colors(fo, lo, loc, ty)
        rn = N.register_colors(fn, ln, locn, tyn)
        if ro != rn:
            bad += 1; print("COLOR DIFF", seed, ssa)
        # liveness over all names
        vals = {name: loc[name] for name in loc}
        a = O.live_after_blocks(fo, lo, vals)
        b = N.live_after_blocks(fn, ln, vals, len(ty))
        if [sorted(s) for s in a] != b:
            bad += 1; print("LIVE DIFF", seed, ssa)
print("bad", bad)
