# error: argument 1 of twice() may be None
def twice(n: int) -> int:
    return n * 2


def run(n: int | None, opts: list[int | None]):
    if n is None:
        return
    yield from (0 for i in opts if (n := i) is None)  # (an item may be None, so n may)
    yield twice(n)


print(list(run(3, [None])))
