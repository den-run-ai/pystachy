"""List (and with --apply, fix) methods whose signature differs between a class and its secondary bases.
usage: align.py [--apply] CLASSNAME...   Searches mypy/*.py for the classes."""
import ast, glob, sys
apply = "--apply" in sys.argv
names = [a for a in sys.argv[1:] if a != "--apply"]
classes = {}
srcs = {}
for path in sorted(glob.glob("mypy/*.py")):
    src = open(path).read()
    srcs[path] = src
    for n in ast.parse(src).body:
        if isinstance(n, ast.ClassDef):
            classes.setdefault(n.name, (path, n))
def base_names(n):
    out = []
    for b in n.bases:
        if isinstance(b, ast.Subscript):
            b = b.value
        if isinstance(b, ast.Name):
            out.append(b.id)
        elif isinstance(b, ast.Attribute):
            out.append(b.attr)
    return out
def methods(cname, seen=None):
    # name -> (path, node) for cname and its ancestors, nearest first
    seen = seen if seen is not None else set()
    out = {}
    if cname not in classes or cname in seen:
        return out
    seen.add(cname)
    path, n = classes[cname]
    for d in n.body:
        if isinstance(d, ast.FunctionDef):
            out.setdefault(d.name, (path, d, cname))
    for b in base_names(n):
        for k, v in methods(b, seen).items():
            out.setdefault(k, v)
    return out
def sig(d):
    a = d.args
    ps = [ast.unparse(x.annotation) if x.annotation else "" for x in a.posonlyargs + a.args]
    ks = sorted((x.arg, ast.unparse(x.annotation) if x.annotation else "") for x in a.kwonlyargs)
    return (ps, ks, bool(a.vararg), bool(a.kwarg), ast.unparse(d.returns) if d.returns else "", sorted(ast.unparse(x) for x in d.decorator_list if ast.unparse(x) not in ("abstractmethod", "override")))
def header(path, d):
    lines = srcs[path].split("\n")
    end = d.body[0].lineno - 1
    while end > d.lineno and (lines[end - 1].strip() == "" or lines[end - 1].strip().startswith("#")):
        end -= 1
    return d.lineno, end
edits = []
for cname in names:
    path, n = classes[cname]
    own = {d.name: d for d in n.body if isinstance(d, ast.FunctionDef)}
    for b in base_names(n)[1:]:
        for m, (bpath, bd, bcls) in methods(b).items():
            if m in own and m != "__init__" and sig(own[m]) != sig(bd):
                print(f"{cname}.{m} ({path}:{own[m].lineno}) differs from {bcls}.{m} ({bpath}:{bd.lineno})")
                edits.append((bpath, bd, path, own[m]))
if apply:
    done = set()
    for bpath, bd, path, d in sorted(edits, key=lambda e: (e[0], -e[1].lineno)):
        if (bpath, bd.lineno) in done:
            continue
        done.add((bpath, bd.lineno))
        s, e = header(path, d)
        new = srcs[path].split("\n")[s - 1 : e]
        lines = srcs[bpath].split("\n")
        bs, be = header(bpath, bd)
        lines[bs - 1 : be] = new
        srcs[bpath] = "\n".join(lines)
        open(bpath, "w").write(srcs[bpath])
    print(f"aligned {len(done)} interface methods")
