# What the body of a while loop knows when its test has two copies (walrus_none_while_again.py):
# only what both copies leave. Here a := in the test stores another type on the first pass than
# on later ones.
def union(p=None) -> None:
    # a str on the first pass, an int on later ones
    y: int | str = 0
    n = 0
    while [(y := (p if p is not None else "s")), (p := n + 1)] and n < 3:
        if isinstance(y, int):
            print("int", y + 1)
        else:
            print("str", y.upper())
        n += 1
    print("union", y, p)


def optional(p=None) -> None:
    # an int on the first pass, None on later ones
    y: int | None = None
    n = 0
    while [(y := (0 if p is None else None)), (p := n + 1)] and n < 3:
        print(y, y is None)
        n += 1
    print("optional", y, p)


def fresh(p=None) -> None:
    # a local that the test binds: a str on the first pass, an int on later ones
    n = 0
    while [(y := (p if p is not None else "start")), (p := n + 1)] and n < 3:
        print("fresh", y, isinstance(y, str))
        n += 1
    print("fresh", y, p)


def leaves(p=None) -> None:
    # a break carries what the body knows past the loop
    y: int | str = 0
    n = 0
    while not [(y := (p if p is not None else "s")), (p := n + 1)] or n < 5 or not isinstance(y, str):
        n += 1
        if n == 2:
            break
    print("leaves", y, p, n, isinstance(y, int))


union()
optional()
fresh()
leaves()
