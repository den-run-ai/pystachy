# error: *map(...) as the only positional argument of __main__.joined(), with keyword arguments that are not constants, is not supported (CPython takes its items after it evaluates them): pass *list(...)
# CPython evaluates the keyword's value, then takes the sole star's items as it calls joined()
def joined(*xs: str, sep: str = "-") -> str:
    return sep.join(xs)


def pick() -> str:
    print("sep")
    return "+"


print(joined(*map(str.upper, ["a", "b"]), sep=pick()))
