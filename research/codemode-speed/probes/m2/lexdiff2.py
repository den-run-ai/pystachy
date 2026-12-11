"""lexdiff2.py (each lexer's stderr compared too) TREE OLD_LEXER.py [GLOB...]: tokenize every file with the old and the new lexer (hosted in CPython) and
compare the token streams (kind, text, line, esc, part, big), the pragmas and any failure message."""
import glob, importlib.util, os, sys
tree, oldpath = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
from src.pystachy_compiler import diagnostics, lexer as new
spec = importlib.util.spec_from_file_location("src.pystachy_compiler.lexer_old", oldpath)
old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
def toks(mod, src, line):
    lx = mod.Lexer(src, line)
    try:
        ts = lx.file()
    except BaseException as e:   # fail() exits or raises: keep what it said
        return ("fail", type(e).__name__, str(e), getattr(e, "code", None))
    return ([(t.kind, t.text, t.line, t.esc, t.part, t.big) for t in ts], lx.pragmas, lx.pragmalines, lx.i, lx.line, lx.cut, lx.cutline, lx.declared, lx.halt)
globs = sys.argv[3:] or ["tests/**/*.py", "lib/**/*.py", "src/**/*.py", "wasm/*.py", "tools/*.py", "ports/**/*.py", "examples/**/*.py", "bench/**/*.py", "*.py"]
files = sorted({p for g in globs for p in glob.glob(os.path.join(tree, g), recursive=True)})
n = bad = ntok = fails = 0
import io, contextlib
for p in files:
    with open(p, encoding="latin-1", newline="") as f:
        src = f.read()
    for line in (1, 3 * diagnostics.LINES + 1):   # as the main program, and as an imported module
        diagnostics.SRC = p
        ea = io.StringIO()
        with contextlib.redirect_stderr(ea):
            a = toks(old, src, line)
        eb = io.StringIO()
        with contextlib.redirect_stderr(eb):
            b = toks(new, src, line)
        a = (a, ea.getvalue())
        b = (b, eb.getvalue())
        n += 1
        if a[0][0] == "fail": fails += 1
        else: ntok += len(a[0][0])
        if a != b:
            bad += 1
            print("DIFFER", p, line)
print(f"{len(files)} files, {n} runs, {ntok} tokens, {fails} runs that fail in both, {bad} differ")
sys.exit(1 if bad else 0)
