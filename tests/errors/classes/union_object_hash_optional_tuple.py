# error: hash() of tuple[Plain | int,str] | None is not supported
class Plain:
    pass


def f(v: tuple[Plain | int, str] | None) -> int:
    return hash(v)


print(f((1, "a")) == hash((1, "a")), f(None) == hash(None))
