# An int | float local given by a conditional expression one of whose values is an int that
# isinstance() narrowed from another union: the tag and the payload it takes are phis of each
# branch's, which the typed-IR check must follow to prove each read of the payload.
def ident(v: int | str) -> int | str:
    return v


def conditional(x: int | str) -> None:
    if isinstance(x, int):
        y: int | float = x if x > 0 else 0.5
        print(y)
    else:
        print("other")


def by_flag(x: int | str, c: bool) -> None:
    if isinstance(x, int):
        y: int | float = x if c else 0.5
        print(y)


def copied(x: int | str, c: bool) -> None:
    if isinstance(x, int):
        z = x
        y: int | float = z if c else 0.5
        print(y)


def call_result(p: int | str) -> None:
    x = ident(p)
    if isinstance(x, int):
        y: int | float = x if x > 0 else 0.5
        print(y)
    else:
        print("other")


def after_return(d: dict[str, int | str]) -> None:
    x = d["k"]
    if not isinstance(x, int):
        print("other")
        return
    y: int | float = x if x > 0 else 0.5
    print(y)


def excluded(x: int | float) -> None:
    if isinstance(x, (float,)):
        print("other")
        return
    y: int | float = x if x > 0 else 0.5
    print(y)


def in_loop(xs: list[int | float]) -> None:
    for x in xs:
        y: int | float = x if isinstance(x, int) else 2.5
        print(y)


conditional(3)
conditional(-3)
conditional("s")
by_flag(3, True)
by_flag(3, False)
by_flag("s", True)
copied(4, True)
copied(4, False)
call_result(5)
call_result(-5)
call_result("s")
after_return({"k": 6})
after_return({"k": -6})
after_return({"k": "s"})
excluded(7)
excluded(-7)
excluded(1.5)
in_loop([1, 1.5, 2])
