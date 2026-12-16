"""Writes into syntax trees past the loader and the parser, which must go through syntax's logged
writers (put_kids, put_kid, add_kid, put_kind, put_s, put_chk, put_mchk, put_memo).

The driver gives an inference attempt after the first the program as its loader built it: what an
attempt writes into the tree is logged and undone (syntax.undo_writes), and a write that bypasses
the log would reach the next attempt. A function writes a node directly only where it made the node
(a name it binds to mk(), Node() or clone()), or where WRITES lists it with a reason. This scans
assignments and kids mutators by field name; it is not an alias analysis, so a node reached through
another name (ks = n.kids; ks[0] = x) is not seen: tools/test_compiler_state_node_writes.py also
checks restarted compilations against their load.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/pystachy_compiler"

# Modules whose writes build the program as loaded: the parser and the loader, and the lowerings
# they run before any attempt (argparse and ctypes schemas, match statements)
LOADING = {"lexer", "parser", "loader", "syntax", "module", "argparse_schema", "ctypes_schema", "patterns"}
# Fields of a syntax node that no other record of the compiler has
NODE_FIELDS = {"kids", "kind", "chk", "mchk", "memo", "outer", "pyname", "tpsource", "made", "src"}
# Fields other records share with nodes (Ins.s, Ins.line, Values.depth): checked in modules that
# name Node, as only those can hold one in a variable (the subset types every variable)
SHARED_FIELDS = {"s", "line", "depth"}
MAKERS = {"mk", "Node", "clone"}
KIDS_MUTATORS = {"append", "insert", "extend", "pop", "remove", "clear", "sort", "reverse"}

# (module.function, field): direct writes reviewed as writes to records other than the loaded tree
WRITES = {
    # IR instructions: their line, not a node's
    ("expressions.gen_declining_call", "line"): "clear, an Ins it makes",
    # mark A's record of Gen.line, not a node's
    ("program.gen_normalized", "line"): "n, the pipeline.NormalizedProgram it makes",
    # nodes a function made by other means than a name bound to mk(), Node() or clone()
    ("calls.callable_adapter", "kids"): "f.node, the def node it made for the adapter",
    ("calls.gen_adapter_ret", "kids"): "f.node, the def node it made for the adapter",
    ("calls.gen_dispatch_call", "kids"): "g.node, the def node it made for the dispatcher",
    ("calls.gen_star_call", "mchk"): "callee: a part of f = clone(f)",
    ("local_versions.local_versions", "s"): "x: a part of c = clone(...)",
    ("templates.comparison_missing", "kind"): "a part of g.node = clone(f.node) (gen_instance)",
    ("templates.comparison_missing", "s"): "a part of g.node = clone(f.node) (gen_instance)",
    ("templates.comparison_missing", "kids.append"): "a part of g.node = clone(f.node) (gen_instance)",
    ("templates.gen_instance", "kids[]"): "par: a parameter of g.node = clone(f.node)",
    ("declarations.gen_declare_fn", "kids[]"): "p: a parameter of f.tvparams = [clone(p) ...]",
    ("interfaces.gen_iface_table", "line"): "tab, the ITab it makes: its line, not a node's",
    ("interfaces.gen_iface_adapter", "kids"): "f.node, the def node it made for the adapter",
    ("interfaces.with_line", "line"): "n: clone(face.dexpr[op]) (gen_iface_adapter)",
}


def made_names(fn):
    made = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) and n.value.func.id in MAKERS:
            made.update(t.id for t in n.targets if isinstance(t, ast.Name))
    return made


def made_by(obj, made):
    # obj is a name the function made, or a part of one (c.kids[0], c.kids[0].kids[1], ...)
    while isinstance(obj, (ast.Attribute, ast.Subscript)):
        obj = obj.value
    return isinstance(obj, ast.Name) and obj.id in made


def writes(module, tree, shared):
    found = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        made = made_names(fn)
        for n in ast.walk(fn):
            targets = []
            if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    if isinstance(t, ast.Attribute) and (t.attr in NODE_FIELDS or (shared and t.attr in SHARED_FIELDS)) and not (isinstance(t.value, ast.Name) and t.value.id == "self"):
                        targets.append((t.value, t.attr))
                    elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute) and t.value.attr == "kids":
                        targets.append((t.value.value, "kids[]"))
            elif isinstance(n, ast.Delete):
                for t in n.targets:
                    if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute) and t.value.attr == "kids":
                        targets.append((t.value.value, "kids[]"))
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in KIDS_MUTATORS \
                    and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "kids":
                targets.append((n.func.value.value, "kids." + n.func.attr))
            for obj, field in targets:
                if made_by(obj, made):
                    continue
                found.append((f"{module}.{fn.name}", field, n.lineno))
    return found


def validate_sources(sources):
    errors = []
    seen = set()
    for module, text in sorted(sources.items()):
        if module in LOADING:
            continue
        for where, field, line in writes(module, ast.parse(text), re.search(r"\bNode\b", text) is not None):
            seen.add((where, field))
            if (where, field) not in WRITES:
                errors.append(f"{module}.py:{line}: {where} writes a node's {field} directly; use syntax's put_* writers "
                              "(or list the function in check_node_writes.WRITES where it writes a node it made)")
    errors += [f"stale node-write exception: {where} {field}" for where, field in sorted(WRITES.keys() - seen)]
    return errors


def read_sources():
    return {path.stem: path.read_text(encoding="utf-8") for path in sorted(SOURCE.glob("*.py"))}


if __name__ == "__main__":
    problems = validate_sources(read_sources())
    for problem in problems:
        print(problem)
    if not problems:
        print("Compiler writes into loaded syntax trees go through syntax's logged writers")
    raise SystemExit(bool(problems))
