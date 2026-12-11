# A protocol method returns str | None, narrowed by an is None test
from typing import Protocol


class Finder(Protocol):
    def find(self, k: str) -> str | None: ...


class D:
    def __init__(self) -> None:
        self.d = {"a": "1"}

    def find(self, k: str) -> str | None:
        return self.d.get(k)


class Never:
    def find(self, k: str) -> str | None:
        return None


def look(f: Finder, k: str) -> str:
    r = f.find(k)
    if r is None:
        return "-"
    return r.upper() + r


fs: list[Finder] = [D(), Never()]
print([look(f, k) for f in fs for k in ["a", "b"]])
