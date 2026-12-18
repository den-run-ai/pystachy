import mypy.fixup
from mypy.errors import CompileError, Errors
from mypy.options import Options
from mypy.parse import parse


def run(source: str) -> list[str]:
    options = Options()
    options.hide_error_codes = True
    options.native_parser = True
    try:
        errors = Errors(options)
        n = parse(
            source,
            fnam="main",
            module="__main__",
            errors=errors,
            options=options,
            eager=True,
        )
        if errors.is_errors():
            errors.raise_error()
        return n.str_with_options(options).split("\n")
    except CompileError as e:
        return e.messages


for line in run("x = 1\ndef f(a: int) -> int:\n    return a + x\n"):
    print(line)
for line in run("x = = 1\n"):
    print(line)
