"""The parts of the runtime written in the subset, which runtime.py names."""
from __future__ import annotations

# runtime.py names the files that hold the runtime written in the subset, its parts, in the order
# in which the compiler reads them as one module (Loader.include_parts): a line of its own,
# `from runtime_py.NAME import *`, includes runtime_py/NAME.py. A runtime.py that names no part
# holds the whole runtime itself (as before the split, and as a test's may). In a part,
# `from runtime_py.NAME import a, b` names what it uses of another part's, for ruff and readers:
# the parts share one namespace, so the compiler (and CPython, tools/rt_cpython/rt_heap.py)
# skips such an import. tools/split_runtime.py writes runtime.py and the parts' headers.
PARTS_DIR = "runtime_py"


def runtime_parts(src: str) -> list[str]:
    # the paths of the parts that runtime.py's text src names, in order, relative to runtime.py's
    # directory (the loader checks that its statements name the same)
    out: list[str] = []
    head = "from " + PARTS_DIR + "."
    for line in src.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        if line.startswith(head) and line.endswith(" import *"):
            name = line[len(head) : len(line) - 9]
            if part_name(name):
                out.append(PARTS_DIR + "/" + name + ".py")
    return out


def part_name(name: str) -> bool:
    # a part's name: an identifier, as a module's (so that it names a file in runtime_py/ alone)
    if name == "" or ("0" <= name[0] and name[0] <= "9"):
        return False
    for c in name:
        if not (("a" <= c and c <= "z") or ("A" <= c and c <= "Z") or ("0" <= c and c <= "9") or c == "_"):
            return False
    return True


def part_module(module: str) -> bool:
    # does an import of module name a part (runtime_py.NAME)?
    return module.startswith(PARTS_DIR + ".")


def runtime_files(path: str, src: str) -> list[str]:
    # runtime.py's path and those of the parts its text src names: every file the runtime written in
    # the subset is read from
    d = path[: path.rfind("/") + 1] if "/" in path else ""
    return [path] + [d + p for p in runtime_parts(src)]
