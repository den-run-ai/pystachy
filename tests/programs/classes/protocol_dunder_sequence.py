# len(), indexing and iteration of protocol values dispatch to each class's dunder methods
from typing import Iterator, Protocol


class Seq(Protocol):
    def __len__(self) -> int: ...

    def __getitem__(self, i: int) -> int: ...

    def __iter__(self) -> Iterator[int]: ...


class Evens:
    def __init__(self, n: int) -> None:
        self.n = n

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, i: int) -> int:
        if i >= self.n:
            raise IndexError(i)
        return 2 * i

    def __iter__(self) -> Iterator[int]:
        for i in range(self.n):
            yield 2 * i


class Ones:
    def __len__(self) -> int:
        return 3

    def __getitem__(self, i: int) -> int:
        return 1

    def __iter__(self) -> Iterator[int]:
        return iter([1, 1, 1])


def total(s: Seq) -> int:
    t = 0
    for v in s:
        t += v
    return t + len(s) * 100 + s[1]


seqs: list[Seq] = [Evens(4), Ones()]
for s in seqs:
    print(total(s))
