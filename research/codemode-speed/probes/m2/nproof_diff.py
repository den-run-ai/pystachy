"""nproof_diff.py TREE OLD_functions.py PROGRAM: compile PROGRAM with the hosted compiler of TREE, running the old
gen_numeric_flags after each new one and comparing what they leave in the FnInfo. Prints counts."""
import ast, os, sys
tree, oldpath, program = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, tree)
os.chdir(tree)
os.environ["PYSTACHY_HOME"] = tree
sys.setrecursionlimit(100000)
from src.pystachy_compiler import functions
src = open(oldpath).read()
node = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "gen_numeric_flags")
ns = functions.__dict__
code = compile(ast.Module([node], []), oldpath, "exec")
scratch = dict(ns); exec(code, scratch)
old_impl = scratch["gen_numeric_flags"]; new_impl = functions.gen_numeric_flags
stats = {"calls": 0, "differ": 0, "proved": 0, "global_hits": 0}
def both(self, f, body):
    new_impl(self, f, body)
    a = (f.scalar_only, f.scalar_args, dict(f.idnames))
    old_impl(self, f, body)
    b = (f.scalar_only, f.scalar_args, dict(f.idnames))
    stats["calls"] += 1
    stats["proved"] += bool(b[0] or b[1])
    if a != b:
        stats["differ"] += 1
        print("DIFFER", f.ll, a, b)
    # does a numeric global's name occur in the body at all (the case the change touches)?
    pending = list(body); hit = False
    while pending:
        n = pending.pop()
        if n.s in self.gtypes and self.gtypes[n.s] in ["int", "float", "bool"]: hit = True
        pending.extend(n.kids)
    stats["global_hits"] += hit
functions.gen_numeric_flags = both
from tools import wasm_from_source
sys.argv = ["wasm_from_source", program, os.devnull]
code = 0
try:
    wasm_from_source.main()
except SystemExit as e:
    code = e.code
print("RESULT", program, code, stats)
