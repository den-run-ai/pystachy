# error: argument 1 of twice() may be None
def twice(n: int) -> int:
    return n * 2


def run(n: int | None, r: int) -> None:
    if n is None:
        return
    try:
        raise ValueError("test")
    except (TypeError if (n := r) else TypeError):
        print("no")
    except (ValueError if (n := None) is None else TypeError):  # (one := binds None)
        print(twice(n))


run(3, 7)
