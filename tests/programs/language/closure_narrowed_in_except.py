# A nested function that tests a captured variable and reads it in an except clause after its
# try body raised (#2277): the typed-IR check's union proof forgot every fact of storage on the
# edge into the clause, the closure's cell's too, and the default check warned of the read,
# though the program printed what CPython prints. Now the edge keeps the facts after the op that
# raised, whose effects write no cell: a raise, a list's read, an int() that fails.
def in_try(x: str | None, items: list[str]) -> str:
    def f() -> str:
        if x is None:
            return "none"
        try:
            for it in items:
                if it == "boom":
                    raise ValueError(it)
        except ValueError as e:
            return x + ":" + str(e)
        return x
    return f()


def parse(x: str | None, text: str) -> str:
    def f() -> str:
        if x is not None:
            try:
                return str(int(text))
            except ValueError:
                return x + "?"
        return "-"
    return f()


def index(x: str | None, xs: list[int]) -> str:
    def f() -> str:
        if x is not None:
            try:
                return str(xs[5])
            except IndexError:
                return x + "!"
        return "-"
    return f()


print(in_try("x", ["a", "boom"]), in_try("x", ["a"]), in_try(None, []))
print(parse("p", "12"), parse("p", "zz"), parse(None, "1"))
print(index("i", [1]), index("i", [0, 1, 2, 3, 4, 5]))
