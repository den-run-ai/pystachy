"""Split runtime.py, the runtime written in the subset, into parts; join the parts; check them.

runtime.py names its parts, the files of runtime_py/, in the order in which the compiler reads
them as one module. A part holds whole sections (a "# ---------- title ----------" line and the
code under it, up to the next such line), in their order, under a header that this tool writes:
a docstring that lists its sections, the imports of the modules its code uses, and an import of
each name its code uses from another part (for ruff and for readers: the compiler and CPython
skip those imports and read every part into one namespace). PARTS below is the table of parts
and their sections. The code under the headers is never rewritten: a split moves each function's
text unchanged, and --join gives the single file back.

usage: python3 tools/split_runtime.py [--join | --check | --fix] [ROOT]
  (none)   split ROOT/runtime.py, a single file, by PARTS: write runtime_py/ and runtime.py, then
           check that --join gives the same code back
  --join   print the runtime as one file, as it was before the split: runtime.py's docstring,
           the imports, then each part's code, verbatim
  --check  fail unless runtime.py and every part's header are what --fix would write, each part
           holds PARTS's sections and runtime_py/ holds no other file
  --fix    rewrite runtime.py and the parts' headers (after a new section in PARTS, or a use of a
           name that another part defines); the code is kept
ROOT is the checkout (default: this tool's). The check costs about half a second.
"""

import ast
import os
import re
import symtable
import sys

PARTS_DIR = "runtime_py"  # (not runtime/: an editor resolves the package runtime to runtime.py)

# The parts, in order: (file name, title, the titles of its sections in order). Sections never
# move between parts out of order: reading the parts in this order gives the functions in the
# order of the single file, so that the runtime's IR stays byte-identical. No part is named as a
# standard-library module (numbers is one): a script run from inside runtime_py/ has it first on
# sys.path, where such a part would hide the module.
PARTS: list[tuple[str, str, list[str]]] = [
    ("scalars", "Scalars and integers", [
        "scalar math (native ABI, no heap allocations)",
        "checked integer arithmetic and unsigned range arithmetic",
        "the math module's integer functions",
        "any, all and the sums of ints",
        "sum of floats",
        "math.fsum and math.prod",
        "math.hypot, math.dist and math.fma",
    ]),
    ("text", "Text", [
        "str methods",
        "os.path: posixpath's string functions",
        "dict hashing",
        "int and its text: str(i) and int(s, base)",
        'formatting: f"{x:spec}"',
    ]),
    ("bytes", "Bytes and decoding", [
        "bytes",
        "a UTF-8 file's text: CPython's decoding, a chunk at a time",
    ]),
    ("lists", "Lists", [
        "lists: the header and its item array (runtime.c's List)",
    ]),
    ("sets", "Sets", [
        "sets: CPython's table (runtime.c's Set)",
    ]),
    ("dicts", "Dicts", [
        "dicts: CPython's compact ordered layout (runtime.c's Dict)",
    ]),
    ("descriptors", "Values by a type descriptor", [
        "repr, equality and ordering by a type descriptor",
        "keys by descriptor: their hashes, equality and the probes of their tables",
    ]),
    ("dynamic", "Dynamic values", [
        "dynamic values: ==, ordering, hashes and truth of Any's boxes",
        "dynamic values: len(), items, membership, slices and list methods",
        "dynamic values: iteration",
        "dynamic values: what drives an iterator",
        "dynamic values: int(), float(), floor/ceil/trunc, and a set's methods by an Any value",
    ]),
    ("arithmetic", "Promoting ints and arithmetic", [
        "promoting ints (# pystachy: python-int, docs/python-int.md)",
        "dynamic values: arithmetic",
        "floats and ints: division, conversion, rounding, comparison",
    ]),
    ("strs", "Strs", [
        "strs: concatenation and repetition (runtime.c's Str)",
        "strs: chr(), ord(), %c, items, byte slices and comparison",
        "strs by code point: items, slices, searches and cursors (runtime.c's text_*)",
    ]),
]

RUNTIME_DOC = '''"""Pystachy runtime, the part written in the subset itself.

This file names that runtime's parts, the files of runtime_py/, in the order in which the
compiler reads them, as one module: `pystachy rt runtime.py` compiles them like a program, but
each `pys_*` function is defined under its C name with runtime.c's types (bools cross as int),
and the driver links it to runtime.c's bitcode into the cached runtime
(build/runtime-py-<L>-<K>.bc and its .o, named by a hash of what they are built from, the bytes
of this file and of each part among it). runtime.c keeps a prototype of each function moved
here. Programs call these functions exactly as they call runtime.c's, so their IR does not
change (but for an invoke inside a try, where RUNTIME says a function moved here can raise and
runtime.c's could not).

The rules for the parts: functions, imports and docstrings only (nothing runs module code); no
classes; no bools in a pys_* signature; and a function may not use the operation it implements
(math.gcd() inside pys_m_gcd would call itself). The parts share one namespace: each imports the
names it uses from another part, imports that the compiler and CPython skip, for ruff and for
readers. So no part can be imported by itself, by CPython or a tool: those imports form cycles,
and each part's code needs the others' names in its own namespace. CPython runs the runtime as
tools/rt_cpython/rt_heap.py's load() reads it, the parts into one module, where its strs hold bytes
(as pystachy.py reads source files, as Latin-1); a tool that reads the code as one text takes
tools/split_runtime.py's whole_runtime(). That tool writes this file and each part's docstring and
imports from its table of sections; run it with --fix after adding a section or using a name of
another part.
"""
'''

HEADER = re.compile(r"# -{10} (.+) -{10}")
WIDTH = 100


class SplitError(Exception):
    pass


def section_lines(text):
    # the offsets of the section header lines of text, with their titles
    out = []
    at = 0
    for line in text.split("\n"):
        m = HEADER.fullmatch(line)
        if m:
            out.append((at, m.group(1)))
        at += len(line) + 1
    return out


def sections(text):
    # (what precedes the first section, [(title, the section's text up to the next section)])
    found = section_lines(text)
    if not found:
        raise SplitError("no section header (# ---------- title ----------)")
    ends = [at for at, _ in found[1:]] + [len(text)]
    return text[: found[0][0]], [(found[i][1], text[found[i][0] : ends[i]]) for i in range(len(found))]


def is_part_import(node):
    return isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").startswith(PARTS_DIR + ".")


def head_modules(head, where):
    # the modules that a head (a docstring, then imports) imports, as `import NAME` lines: the
    # single file's own, or a part's, whose imports of other parts are skipped
    tree = ast.parse(head, where)
    out = []
    for i, st in enumerate(tree.body):
        if i == 0 and isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
            continue
        if is_part_import(st):
            continue
        if not isinstance(st, ast.Import) or any(a.asname is not None or "." in a.name for a in st.names):
            raise SplitError(f"{where}:{st.lineno}: before the first section, only a docstring and `import NAME` lines")
        out += [a.name for a in st.names]
    return out


def import_block(modules):
    # the modules' import lines: the public ones, then those whose name starts with _ (as _rt),
    # each group sorted and the groups apart
    groups = [sorted({m for m in modules if not m.startswith("_")}), sorted({m for m in modules if m.startswith("_")})]
    return "\n".join("".join(f"import {m}\n" for m in g) for g in groups if g)


def defined(text, where):
    # the names that the top level of a part's code binds (functions, and anything else)
    out = []
    for st in ast.parse(text, where).body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append(st.name)
        elif isinstance(st, (ast.Import, ast.ImportFrom)):
            pass
        else:
            for node in ast.walk(st):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    out.append(node.id)
    return out


def referenced(text, where):
    # the global names that a part's code reads: at its top level (decorators, annotations,
    # defaults) and in its functions, where they are neither local nor an enclosing function's
    out = set()

    def walk(table):
        top = table.get_type() == symtable.SymbolTableType.MODULE
        for s in table.get_symbols():
            if s.is_referenced() and (top or s.is_global()):
                out.add(s.get_name())
        for child in table.get_children():
            walk(child)

    walk(symtable.symtable(text, where, "exec"))
    return out


def import_lines(module, names):
    one = f"from {module} import {', '.join(names)}"
    if len(one) <= WIDTH:
        return one + "\n"
    lines = [f"from {module} import ("]
    cur = "   "
    for n in names:
        if len(cur) + len(n) + 2 > WIDTH:
            lines.append(cur)
            cur = "   "
        cur += f" {n},"
    lines.append(cur)
    lines.append(")")
    return "\n".join(lines) + "\n"


def part_header(index, modules, uses):
    # a part's header: its docstring, its modules' imports and its imports of other parts' names
    # (uses: part index -> the names it reads from that part)
    name, title, titles = PARTS[index]
    doc = f'"""{title}: a part of the runtime written in the subset, which runtime.py names.\n\nSections:\n'
    doc += "".join(f"    {t}\n" for t in titles)
    doc += "\ntools/split_runtime.py writes this docstring and the imports below it from its table of\n"
    doc += "sections; run it with --fix after adding a section or using a name of another part.\n\"\"\"\n"
    out = doc + import_block(modules)
    parts = [i for i in range(len(PARTS)) if i in uses]
    if parts:
        out += ("\n" if modules else "") + "".join(import_lines(f"{PARTS_DIR}.{PARTS[i][0]}", sorted(uses[i])) for i in parts)
    return out


def manifest():
    return RUNTIME_DOC + "".join(f"from {PARTS_DIR}.{name} import *\n" for name, _, _ in PARTS)


def table_problems():
    # what is wrong with PARTS itself: a name that is no identifier, a standard-library module's
    # name, or a name or section given twice
    problems = []
    names = [name for name, _, _ in PARTS]
    titles = [t for _, _, ts in PARTS for t in ts]
    for name in names:
        if not name.isidentifier() or not name.isascii():
            problems.append(f"PARTS: {name!r} is no module name")
        elif name in sys.stdlib_module_names:
            problems.append(f"PARTS: {name!r} is a standard-library module's name, which a part would hide where runtime_py/ is on sys.path")
    problems += [f"PARTS: the part {n!r} is given twice" for n in sorted({n for n in names if names.count(n) > 1})]
    problems += [f"PARTS: the section {t!r} is given twice" for t in sorted({t for t in titles if titles.count(t) > 1})]
    return problems


def build(bodies, modules):
    # runtime.py and each part, from each part's code (its sections' text) and the modules that
    # the runtime imports: {path relative to the root: text}
    if table_problems():
        raise SplitError("\n".join(table_problems()))
    defs = {}
    for i, body in enumerate(bodies):
        for n in defined(body, PARTS[i][0]):
            if n in defs:
                raise SplitError(f"{n} is defined twice: in {PARTS[defs[n]][0]} and in {PARTS[i][0]}")
            defs[n] = i
    files = {"runtime.py": manifest()}
    for i, body in enumerate(bodies):
        refs = referenced(body, PARTS[i][0])
        uses = {}
        for n in refs:
            if n in defs and defs[n] != i:
                uses.setdefault(defs[n], set()).add(n)
        mods = [m for m in modules if m in refs]
        files[f"{PARTS_DIR}/{PARTS[i][0]}.py"] = part_header(i, mods, uses) + "\n\n" + body
    return files


def assign(found, where):
    # the sections found (titles, in order) to PARTS: [the indices of each part's sections]
    titles = [t for t, _ in found]
    want = [t for _, _, ts in PARTS for t in ts]
    if titles != want:
        extra = [t for t in titles if t not in want]
        missing = [t for t in want if t not in titles]
        msg = f"{where}: its sections are not PARTS's, in order"
        if extra:
            msg += "; not in PARTS: " + ", ".join(repr(t) for t in extra)
        if missing:
            msg += "; missing: " + ", ".join(repr(t) for t in missing)
        raise SplitError(msg + " (edit PARTS in tools/split_runtime.py)")


def split_text(text):
    # the files of a split of the single-file runtime text: {path: text}
    head, found = sections(text)
    assign(found, "runtime.py")
    modules = head_modules(head, "runtime.py")
    bodies = []
    k = 0
    for i, (_, _, titles) in enumerate(PARTS):
        body = "".join(found[k + j][1] for j in range(len(titles)))
        k += len(titles)
        if i < len(PARTS) - 1:
            if not body.endswith("\n\n\n") or body.endswith("\n\n\n\n"):
                raise SplitError(f"runtime.py: two blank lines must end the code before section {found[k][0]!r}")
            body = body[:-2]
        elif not body.endswith("\n") or body.endswith("\n\n"):
            raise SplitError("runtime.py must end with one newline")
        bodies.append(body)
    files = build(bodies, modules)
    joined = join_files(files)
    joined_head, _ = sections(joined)
    if joined[len(joined_head) :] != text[len(head) :] or sorted(head_modules(joined_head, "joined")) != sorted(modules):
        raise SplitError("joining the parts does not give runtime.py's code back")
    return files


def manifest_parts(text, where):
    # the part names that runtime.py's text includes (from runtime_py.NAME import *), in order
    out = []
    for st in ast.parse(text, where).body:
        if is_part_import(st):
            if len(st.names) != 1 or st.names[0].name != "*":
                raise SplitError(f"{where}:{st.lineno}: runtime.py includes a part as `from {PARTS_DIR}.NAME import *`")
            out.append(st.module[len(PARTS_DIR) + 1 :])
    return out


def split_part(text, where):
    # (a part's header, its code from its first section on)
    found = section_lines(text)
    if not found:
        raise SplitError(f"{where}: no section header (# ---------- title ----------)")
    return text[: found[0][0]], text[found[0][0] :]


def join_files(files):
    # the single-file runtime of files ({path: text}): runtime.py's docstring, the imports of the
    # parts' modules, then the parts' code, each after two blank lines
    doc = files["runtime.py"]
    tree = ast.parse(doc, "runtime.py")
    if not tree.body or not isinstance(tree.body[0], ast.Expr) or not isinstance(tree.body[0].value, ast.Constant):
        raise SplitError("runtime.py has no docstring")
    lines = doc.split("\n")
    doc = "\n".join(lines[: tree.body[0].end_lineno]) + "\n"
    modules = []
    bodies = []
    for name in manifest_parts(files["runtime.py"], "runtime.py"):
        path = f"{PARTS_DIR}/{name}.py"
        if path not in files:
            raise SplitError(f"runtime.py names {path}, which is missing")
        head, body = split_part(files[path], path)
        modules += [m for m in head_modules(head, path) if m not in modules]
        bodies.append(body)
    return doc + import_block(modules) + "\n\n" + "\n\n".join(bodies)


def whole_runtime(path):
    """The runtime written in the subset as one text: that of the runtime.py at path (or in the
    directory path), or, where it names parts, the single file that --join prints (for a tool that
    reads or rewrites the runtime's code, as tools/test_rtcheck_memory.py's seeded bugs). Read as
    Latin-1, a character a byte."""
    files = read_files(path)
    return join_files(files) if len(files) > 1 else files["runtime.py"]


def runtime_paths(path):
    """The files of the runtime.py at path (or in the directory path): its own, then its parts'."""
    path = os.path.join(path, "runtime.py") if os.path.isdir(path) else os.fspath(path)
    with open(path, encoding="latin-1", newline="") as f:
        names = manifest_parts(f.read(), path)
    return [path] + [os.path.join(os.path.dirname(path), PARTS_DIR, f"{name}.py") for name in names]


def read_files(path):
    # {"runtime.py": the text of the runtime.py at path (or in the directory path), and
    #  "runtime_py/NAME.py": each part's}
    paths = runtime_paths(path)
    files = {}
    for i, p in enumerate(paths):
        try:
            with open(p, encoding="latin-1", newline="") as f:
                files["runtime.py" if i == 0 else f"{PARTS_DIR}/{os.path.basename(p)}"] = f.read()
        except OSError:
            raise SplitError(f"runtime.py names {PARTS_DIR}/{os.path.basename(p)}, which is missing") from None
    return files


def read_tree(root):
    return read_files(os.path.join(root, "runtime.py"))


def expected(files):
    # what --fix makes of files ({path: text}): the code kept, runtime.py and the headers written
    bodies = []
    problems = []
    for i, (name, _, titles) in enumerate(PARTS):
        path = f"{PARTS_DIR}/{name}.py"
        if path not in files:
            problems.append(f"{path} is missing")
            bodies.append("")
            continue
        head, body = split_part(files[path], path)
        found = [t for _, t in section_lines(body)]
        if found != titles:
            problems.append(f"{path}: sections {found}, but PARTS gives {titles} (edit PARTS in tools/split_runtime.py)")
        bodies.append(body)
    if problems:
        raise SplitError("\n".join(problems))
    modules = []
    for path in files:
        if path != "runtime.py":
            modules += [m for m in head_modules(split_part(files[path], path)[0], path) if m not in modules]
    return build(bodies, modules)


def check(root):
    problems = table_problems()
    if problems:
        return problems
    files = read_tree(root)
    if manifest_parts(files["runtime.py"], "runtime.py") != [name for name, _, _ in PARTS]:
        problems.append("runtime.py does not include PARTS's parts, in order")
    try:
        want = expected(files)
    except SplitError as e:
        return problems + str(e).split("\n")
    for path in sorted(want):
        if files.get(path) != want[path]:
            problems.append(f"{path}: its header (docstring and imports) is not what --fix writes" if path != "runtime.py" else "runtime.py is not what --fix writes")
    own = {f"{name}.py" for name, _, _ in PARTS}
    for entry in sorted(os.listdir(os.path.join(root, PARTS_DIR))):
        if entry not in own and entry != "__pycache__":
            problems.append(f"{PARTS_DIR}/{entry} is no part of PARTS (the compiler would not read it)")
    return problems


def write(root, files):
    os.makedirs(os.path.join(root, PARTS_DIR), exist_ok=True)
    for path, text in files.items():
        with open(os.path.join(root, path), "w", encoding="latin-1", newline="") as f:
            f.write(text)


def main(argv):
    mode = ""
    args = []
    for a in argv:
        if a in ("--join", "--check", "--fix"):
            if mode:
                return usage()
            mode = a
        elif a.startswith("-"):
            return usage()
        else:
            args.append(a)
    if len(args) > 1:
        return usage()
    root = args[0] if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        if mode == "":
            with open(os.path.join(root, "runtime.py"), encoding="latin-1", newline="") as f:
                text = f.read()
            if manifest_parts(text, "runtime.py"):
                raise SplitError("runtime.py names parts already (--check checks them, --join joins them)")
            write(root, split_text(text))
            print(f"split_runtime: wrote runtime.py and {len(PARTS)} parts in {PARTS_DIR}/")
        elif mode == "--join":
            sys.stdout.buffer.write(join_files(read_tree(root)).encode("latin-1"))
        elif mode == "--fix":
            files = read_tree(root)
            want = expected(files)
            write(root, {p: t for p, t in want.items() if files.get(p) != t})
            print(f"split_runtime: {sum(1 for p in want if files.get(p) != want[p])} files rewritten")
        else:
            problems = check(root)
            if problems:
                for p in problems:
                    print(f"split_runtime: {p}", file=sys.stderr)
                print("split_runtime: run python3 tools/split_runtime.py --fix (after editing PARTS for a new section)", file=sys.stderr)
                return 1
            print(f"split_runtime: runtime.py and its {len(PARTS)} parts agree with PARTS")
    except (SplitError, SyntaxError) as e:
        print(f"split_runtime: {e}", file=sys.stderr)
        return 1
    return 0


def usage():
    print("usage: python3 tools/split_runtime.py [--join | --check | --fix] [ROOT]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
