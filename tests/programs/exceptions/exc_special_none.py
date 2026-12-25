# e.__repr__() and e.__str__() of a builtin exception that may be None: None defines both, so
# the call answers for None with repr(None) and str(None), as CPython's does (#2258)
def show(e: BaseException | None) -> str:
    return e.__repr__() + " / " + e.__str__()


def caught(k: int) -> Exception | None:
    try:
        return None if k == 0 else [ValueError("bad"), KeyError("k")][k - 1]
    finally:
        print("made", k)


def last(xs: list[int]) -> ValueError | None:
    found: ValueError | None = None
    for x in xs:
        try:
            if x < 0:
                raise ValueError(f"negative: {x}")
        except ValueError as e:
            found = e
    return found


print(show(ValueError("bad")), show(None), show(OSError(2, "gone")), sep="; ")
print(caught(0).__repr__(), caught(1).__str__(), caught(2).__repr__())
print(last([1, -2, -3]).__str__(), last([1]).__str__(), last([]).__repr__())
