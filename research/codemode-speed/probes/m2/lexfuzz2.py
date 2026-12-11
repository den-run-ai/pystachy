"""lexfuzz.py TREE OLD_LEXER.py N: random sources (special characters, mutated corpus lines) through both lexers."""
import glob, importlib.util, os, random, sys, io, contextlib
tree, oldpath, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, tree)
from src.pystachy_compiler import diagnostics, lexer as new
spec = importlib.util.spec_from_file_location("src.pystachy_compiler.lexer_old", oldpath)
old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
def toks(mod, src, line):
    lx = mod.Lexer(src, line)
    try:
        ts = lx.file()
    except BaseException as e:
        return ("fail", type(e).__name__, str(e), getattr(e, "code", None))
    return ([(t.kind, t.text, t.line, t.esc, t.part, t.big) for t in ts], lx.pragmas, lx.pragmalines, lx.i, lx.line, lx.cut, lx.cutline, lx.declared, lx.halt)
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 20261211)
lines = []
for p in sorted(glob.glob(os.path.join(tree, "tests/programs/*/*.py")))[::40] + sorted(glob.glob(os.path.join(tree, "tests/errors/*/*.py")))[::10]:
    lines += open(p, encoding="latin-1", newline="").read().split("\n")
ALPHA = [" ", " ", "\t", "\f", "\n", "\n", "\r", "\\", "\\\n", "#", "# pystachy: dynamic-any", "'", '"', "'''", '"""', "f'", "{", "}", "(", ")", "[", "]", ".", "..", "...", "1", "0x", "1e", "_", "a", "Z", "if", "def",
         ":", ":=", "->", "**=", "//", "!", "!=", "$", "?", "`", "@", ";", ",", "\x00", "\x01", "\x7f", "\x80", "\xa0", "\xc3\xa9", "\xe2\x80\x8b", "\xef\xbb\xbf", "\xff", "rb'", "u\"", "x = 1", "lambda"]
bad = fails = 0
for k in range(N):
    mode = rng.random()
    if mode < 0.5:
        src = "".join(rng.choice(ALPHA) for _ in range(rng.randint(0, 30)))
    else:
        ls = [rng.choice(lines) for _ in range(rng.randint(1, 6))]
        src = "\n".join(ls)
        for _ in range(rng.randint(0, 4)):
            at = rng.randint(0, len(src))
            src = src[:at] + rng.choice(ALPHA) + src[at + rng.randint(0, 2):]
    for line in (1, 3 * diagnostics.LINES + 1):
        diagnostics.SRC = "fuzz.py"
        ea = io.StringIO()
        with contextlib.redirect_stderr(ea):
            a = toks(old, src, line)
        eb = io.StringIO()
        with contextlib.redirect_stderr(eb):
            b = toks(new, src, line)
        fails += a[0] == "fail"
        a = (a, ea.getvalue()); b = (b, eb.getvalue())
        if a != b:
            bad += 1
            if bad <= 5: print("DIFFER", repr(src), line, a, b, sep="\n  ")
print(f"{N} sources x2, {fails} runs that fail in both, {bad} differ")
sys.exit(1 if bad else 0)
