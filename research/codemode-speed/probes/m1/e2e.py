import importlib.util, sys, ast
D = sys.argv[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
mods = [load("o", D + "/tir_old.py"), load("n5", D + "/tir_new.py"), load("n6", D + "/tir_step6.py")]
texts = []
for path in ("/home/user/pystachy-main/tools/test_tir_wasm.py", "/home/user/pystachy-main/tools/test_wasm_from_source.py"):
    tree = ast.parse(open(path).read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "function @" in node.value and "\n" in node.value:
            texts.append(node.value)
        elif isinstance(node, ast.JoinedStr):
            pass
texts.append(open("/home/user/pystachy-main/wasm/test_gc_packed.tir").read())
texts = list(dict.fromkeys(texts))
def run(T, text, eh, roots):
    try:
        e = T.Emitter(T.parse(text), eh, roots)
        return ("ok", bytes(e.module()), [list(s) for s in e.sites])
    except T.Refused as exc:
        return ("refused", exc.what)
    except Exception as exc:
        return ("crash", type(exc).__name__, str(exc))
kinds = {}; bad = 0; twice = 0
for text in texts:
    for eh in (False, True):
        for roots in (False, True):
            rs = [run(T, text, eh, roots) for T in mods]
            kinds[rs[0][0]] = kinds.get(rs[0][0], 0) + 1
            if not (rs[0] == rs[1] == rs[2]):
                bad += 1; print("DIFF", text[:80].replace("\n", "|"), eh, roots, [r[0] for r in rs], [r[1:] if r[0] != "ok" else len(r[1]) for r in rs])
print(len(texts), "texts", kinds, "bad", bad)
