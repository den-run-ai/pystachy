# round(x, n) of an int with an n that may be None or a float: None is round(x), a float raises
# CPython's TypeError, and an x of None raises its own TypeError first.


def rnd(x: int | None, n: float | None) -> None:
    try:
        print(round(x, n))
    except TypeError as e:
        print("TypeError", e)


def narrowed(x: int | None, n: float | None) -> None:
    if x is not None:
        try:
            print(round(x, n))
        except TypeError as e:
            print("TypeError", e)


def flag(b: bool, n: float | None) -> None:
    try:
        print(round(b, n))
    except TypeError as e:
        print("TypeError", e)


for x in [5, -1234, None]:
    for n in [None, 2.0, -1.5]:
        rnd(x, n)
        narrowed(x, n)
flag(True, None)
flag(False, 0.0)
