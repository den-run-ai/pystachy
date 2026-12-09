# A list of None so far, whose type the items decide, extended by a generator of strings or
# objects: its type widens to hold them and None, as before generators streamed into lists (#1841)
from typing import Iterator


def words() -> Iterator[str]:
    yield "hello"
    yield "world"


class P:
    def __init__(self, n: int) -> None:
        self.n = n

    def __repr__(self) -> str:
        return f"P({self.n})"


def ps() -> Iterator[P]:
    yield P(1)
    yield P(2)


xs = [None]
xs.extend(words())
print(xs, xs[0] is None, len(xs))
ys = [None, None]
ys.extend(ps())
ys.append(None)
print(ys, [y is None for y in ys])
