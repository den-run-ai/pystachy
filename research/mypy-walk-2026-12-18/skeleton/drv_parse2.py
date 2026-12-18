import mypy.fixup
from mypy.errors import CompileError, Errors
from mypy.nodes import MypyFile
from mypy.options import Options
from mypy.parse import parse


def tree_of(source: str) -> MypyFile:
    options = Options()
    options.hide_error_codes = True
    options.native_parser = True
    errors = Errors(options)
    n = parse(source, fnam="main", module="__main__", errors=errors, options=options, eager=True)
    if errors.is_errors():
        errors.raise_error()
    return n


def run(source: str) -> list[str]:
    try:
        n = tree_of(source)
        out = [f"statements: {len(n.defs)}"]
        for s in n.defs:
            out.append(f"line {s.line} column {s.column} end {s.end_line}")
        return out
    except CompileError as e:
        return e.messages


for line in run("x = 1\ndef f(a: int) -> int:\n    return a + x\n\nclass C(B):\n    y: str = 'a'\n"):
    print(line)
for line in run("x = = 1\n"):
    print(line)
