import importlib.util, random, sys
D = sys.argv[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
O = load("tir_old", D + "/tir_old.py")
N = load("tir_new", D + "/" + sys.argv[2])
class Times:
    def safepoint(self, x): pass
def make(T, rng, ssa):
    fn = T.Func("@f")
    count = rng.randint(1, 9)
    np_ = rng.randint(0, 3)
    fn.ptypes = [rng.choice(["int", "list[int]", "str", "float"]) for _ in range(np_)]
    nt = rng.randint(0, 80)
    slots = [f"%s{k}" for k in range(rng.randint(0, 3))]
    fn.slots = {s: "list[int]" for s in slots}
    names = [f"%t{k}" for k in range(nt)]
    allnames = names + slots + [f"%a{j}" for j in range(np_)] + ["7", "@g"]
    fn.cold = {"k": f"b{rng.randrange(count)}"}
    free = names[:]; rng.shuffle(free)
    def res():
        if ssa:
            return free.pop() if free else None
        return rng.choice(names) if names else None
    for b in range(count):
        block = T.Block(f"b{b}")
        for _ in range(rng.randint(0, 2)):
            r = res()
            if r is None: break
            phi = T.Inst("phi"); phi.res = [r]
            phi.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(1, 3))]
            phi.args = [T.Operand("list[int]", rng.choice(allnames)) for _ in phi.targets]
            block.code.append(phi)
        for _ in range(rng.randint(0, 9)):
            op = rng.choice(["check", "op", "icall", "icall", "store", "landing", "vtuple.make", "mach.addr", "gen.promise", "cast", "alloc.fixed"])
            inst = T.Inst(op)
            k = 1 if op in ("mach.addr", "gen.promise", "cast") and rng.random() < 0.9 else rng.randint(0, 2)
            inst.res = [r for r in (res() for _ in range(k)) if r is not None]
            inst.args = [T.Operand(rng.choice(["list[int]", "int", "%ptr"]), rng.choice(allnames)) for _ in range(rng.randint(0, 3))]
            inst.t = rng.choice(["%ptr", "list[int]", "int"])
            if op == "check": inst.fields = {"key": "k"}
            block.code.append(inst)
        end = T.Inst("br")
        end.targets = [f"b{rng.randrange(count)}" for _ in range(rng.randint(0, 3))]
        block.code.append(end)
        fn.blocks.append(block)
    return fn
def cyclic(fn):
    bases = {}
    values = {f"%a{j}" for j in range(len(fn.ptypes))} | set(fn.slots) | {r for b in fn.blocks for i in b.code for r in i.res}
    for b in fn.blocks:
        for i in b.code:
            if (len(i.res) == 1 and i.args and i.args[0].v in values and i.args[0].v not in fn.slots
                    and (i.op in ("mach.addr", "gen.promise") or (i.op == "cast" and O.reference_type(i.args[0].t) and O.reference_type(i.t)))):
                bases[i.res[0]] = i.args[0].v
    for s0 in bases:
        at = s0; k = 0
        while at in bases:
            at = bases[at]; k += 1
            if k > len(bases) + 1: return True
    return False
def run(T, fn):
    e = object.__new__(T.Emitter)
    e.guest_roots = True; e.collecting = {fn.name}; e.times = Times(); e.fn = fn
    e.bindex = {b.label: k for k, b in enumerate(fn.blocks)}
    e.fnindex = {}; e.rooted = set()
    r = e.spill_sets(fn)
    return r, [[list(i.keep) for i in b.code] for b in fn.blocks]
bad = 0; nonempty = 0
for seed in range(int(sys.argv[3])):
    if seed % 100 == 0: print("seed", seed, flush=True)
    for ssa in (False, True):
        N.LIVE_ROW_WORDS = 0 if seed % 4 == 0 else 1 << 18
        if cyclic(make(O, random.Random(seed), ssa)):
            continue
        a = run(O, make(O, random.Random(seed), ssa))
        b = run(N, make(N, random.Random(seed), ssa))
        nonempty += sum(1 for blk in a[1] for k in blk if k)
        if a != b:
            bad += 1; print("SPILL DIFF", seed, ssa)
print("bad", bad, "nonempty keeps", nonempty)
