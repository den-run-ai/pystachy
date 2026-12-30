# a function's local with the name of a module global bound to a literal: the local's format,
# known only when it runs
FMT = "{}!"


def f(FMT: str) -> str:
    return FMT.format(1)


print(f("{}?"))
