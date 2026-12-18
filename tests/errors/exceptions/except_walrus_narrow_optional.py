# error: argument 1 of twice() may be None
def twice(n: int) -> int:
    return n * 2


def run(n: int | None, o: int | None) -> None:
    if n is None:
        return
    try:
        raise ValueError("test")
    except (ValueError if (n := o) is None else TypeError):  # (o may be None, so n may)
        print(twice(n))


run(3, None)
