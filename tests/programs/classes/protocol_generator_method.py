# A protocol method returning an iterator: one class's is a generator, another's returns iter() of a list
from typing import Iterator, Protocol


class Source(Protocol):
    def items(self, k: int) -> Iterator[str]: ...


class Letters:
    def items(self, k: int) -> Iterator[str]:
        for i in range(k):
            yield "abc"[i % 3]


class Words:
    def __init__(self) -> None:
        self.words = ["x", "yy", "zzz"]

    def items(self, k: int) -> Iterator[str]:
        return iter(self.words[:k])


def take(s: Source) -> list[str]:
    return list(s.items(2)) + [w for w in s.items(3)]


print(take(Letters()), take(Words()))
