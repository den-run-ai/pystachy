# error: argument 1 of twice() may be None
def twice(n: int) -> int:
    return n * 2


def run(n: int | None, xs: list[int], opts: list[int | None]):
    j = 5
    if n is None:
        return
    yield from (k for k in xs if [(n := j) for j in opts])  # (the comprehension's j)
    yield twice(n)


print(list(run(3, [1], [None])))
