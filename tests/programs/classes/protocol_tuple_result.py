# A protocol method returns a tuple, unpacked and indexed
from typing import Protocol


class Splitter(Protocol):
    def split(self, s: str) -> tuple[str, int]: ...


class First:
    def split(self, s: str) -> tuple[str, int]:
        return s[:1], len(s)


class Last:
    def split(self, s: str) -> tuple[str, int]:
        return s[-1:], -len(s)


def use(p: Splitter) -> str:
    head, n = p.split("hello")
    t = p.split("ab")
    return f"{head}{n}{t[0]}{t[1]}"


print(use(First()), use(Last()))
