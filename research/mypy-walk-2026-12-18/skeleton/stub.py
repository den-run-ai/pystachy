"""Replace the bodies of functions with a raise and commit.  usage: stub.py LABEL FILE REASON NAME [NAME...]   (NAME is f or Class.m)"""
import ast, subprocess, sys
label, path, reason, names = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
src = open(path).read()
lines = src.split("\n")
tree = ast.parse(src)
spans = []
def find(body, parts):
    for n in body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == parts[0]:
            if len(parts) == 1:
                return n
            return find(n.body, parts[1:])
    return None
for name in names:
    n = find(tree.body, name.split("."))
    if n is None or isinstance(n, ast.ClassDef):
        sys.exit(f"no function {name} in {path}")
    first = n.body[0]
    start = first.lineno
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) and len(n.body) > 1:
        start = n.body[1].lineno  # keep the docstring
    end = n.body[-1].end_lineno
    indent = " " * (n.col_offset + 4)
    spans.append((start, end, indent, name))
for start, end, indent, name in sorted(spans, reverse=True):
    lines[start - 1 : end] = [f"{indent}raise NotImplementedError({reason!r})"]
open(path, "w").write("\n".join(lines))
g = ["git", "-c", "user.name=probe", "-c", "user.email=probe@example.invalid"]
subprocess.run(g + ["add", "-A"], check=True)
subprocess.run(g + ["commit", "-q", "-m", f"{label} [stubbed: {', '.join(names)}] :: {path}"], check=True)
print(f"stubbed {len(names)} function(s) in {path} [{label}]")
