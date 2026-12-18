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
    # the lines of d's def header, the last without a body that shares its line
    lines = srcs[path].split("\n")
    first = d.body[0]
    if first.lineno > d.lineno and not lines[first.lineno - 1].lstrip().startswith(")"):
        end = first.lineno - 1
        while end > d.lineno and (lines[end - 1].strip() == "" or lines[end - 1].strip().startswith("#")):
            end -= 1
        return lines[d.lineno - 1 : end]
    out = lines[d.lineno - 1 : first.lineno]
    seg = ast.get_source_segment(srcs[path], first)
    assert out[-1].rstrip().endswith(seg), out[-1]
    out[-1] = out[-1].rstrip()[: -len(seg)].rstrip()
    return out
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
        if (bpath, bd.name, bd.lineno) in done:
            continue
        # every def of that name in the base class (an overload group) becomes one abstract method
        tree = ast.parse(srcs[bpath])
        group = None
        for c in ast.walk(tree):
            if isinstance(c, ast.ClassDef):
                ds = [x for x in c.body if isinstance(x, ast.FunctionDef) and x.name == bd.name]
                if any(x.lineno == bd.lineno for x in ds):
                    group = ds
        start = min([x.lineno for x in group[0].decorator_list] + [group[0].lineno])
        end = group[-1].end_lineno
        decos = [ast.unparse(x) for x in d.decorator_list if ast.unparse(x) not in ("overload", "override")]
        new = ["    @" + x for x in decos] + ["    @abstractmethod"] + header(path, d) + ["        raise NotImplementedError"]
        lines = srcs[bpath].split("\n")
        lines[start - 1 : end] = new
        srcs[bpath] = "\n".join(lines)
        ast.parse(srcs[bpath])
        open(bpath, "w").write(srcs[bpath])
        for x in group:
            done.add((bpath, bd.name, x.lineno))
    print(f"aligned {len(done)} interface defs")
