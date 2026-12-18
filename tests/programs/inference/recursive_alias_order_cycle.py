# Ordering recursive values that hold themselves: each ordering follows the first unequal
# items, so distinct cycles raise RecursionError, as CPython's do, rather than looping forever
type Value = int | list[Value]


def attempt(name: str, x: Value, y: Value) -> None:
    try:
        print(name, x < y, x <= y, x > y, x >= y)
    except RecursionError:
        print(name, "RecursionError")


def cycles() -> None:
    a: list[Value] = []
    a.append(a)
    b: list[Value] = []
    b.append(b)
    b.append(0)
    attempt("lengths differ", a, b)
    attempt("swapped", b, a)
    attempt("itself", a, a)
    c: list[Value] = [1]
    c.append(c)
    d: list[Value] = [1]
    d.append(d)
    attempt("equal lengths", c, d)
    try:
        print(a < b)
    except RecursionError:
        print("list RecursionError")
    try:
        print(sorted([b, a]))
    except RecursionError:
        print("sorted RecursionError")
    attempt("after", [1, 2], [1, 3])


def shared() -> None:
    s: list[Value] = [5]
    s.append(s)
    p: list[Value] = [s, 1]
    q: list[Value] = [s, 2]
    attempt("shared", p, q)
    deep: Value = 0
    other: Value = 1
    for _ in range(100):
        deep = [deep]
        other = [other]
    attempt("deep", deep, other)


cycles()
shared()
