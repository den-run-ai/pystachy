# error: argument 1 of twice() may be None
def twice(n: int) -> int:
    return n * 2


def run(n: int | None, opts: list[int | None]) -> None:
    i = 5
    if n is None:
        return
    try:
        raise ValueError("test")
    except (ValueError if [(n := i) for i in opts] else TypeError):  # (the comprehension's i)
        print(twice(n))


run(3, [None])
