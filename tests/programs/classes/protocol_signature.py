# A protocol call reaches an implementation that takes its parameters as the protocol does: the
# same names where a call may name them, the same literal defaults, extra trailing defaults, an
# override's own body, a static method, keyword-only and positional-only parameters.
from typing import Protocol


class Shape(Protocol):
    def scaled(self, by: int, label: str = "s", neg: int = -1, on: bool = True, z: float = 0.5, n: str | None = None) -> str: ...

    def __getitem__(self, i: int) -> int: ...


class Square:
    def scaled(self, by: int, label: str = "s", neg: int = -1, on: bool = True, z: float = 0.5, n: str | None = None, extra: int = 7) -> str:
        return f"{label}{by * 4 + extra + neg} {on} {z} {n}"

    def __getitem__(self, index: int) -> int:
        return index * 2


class Big(Square):
    def scaled(self, by: int, label: str = "s", neg: int = -1, on: bool = True, z: float = 0.5, n: str | None = None, extra: int = 100) -> str:
        return f"big {label}{by + extra + neg} {on} {z} {n}"


class Tool:
    @staticmethod
    def scaled(by: int, label: str = "s", neg: int = -1, on: bool = True, z: float = 0.5, n: str | None = None) -> str:
        return f"tool {label}{by}{neg}"

    def __getitem__(self, i: int) -> int:
        return -i


def use(s: Shape) -> str:
    return s.scaled(1) + " | " + s.scaled(by=2, label="t", n="x") + " | " + s.scaled(3, "u", 0, False, 1.5) + " | " + str(s[5])


def pick(big: bool) -> Square:
    return Big() if big else Square()


shapes: list[Shape] = [Square(), pick(True), Tool()]
for s in shapes:
    print(use(s))


class Named(Protocol):
    def put(self, key: str, *, count: int = 1) -> str: ...


class Bag:
    def put(self, key: str, count: int = 1) -> str:
        return key * count


class Shelf:
    def put(self, key: str, *, count: int = 1, mark: str = "!") -> str:
        return key + str(count) + mark


ns: list[Named] = [Bag(), Shelf()]
print([n.put("a") for n in ns], [n.put(key="b", count=3) for n in ns])


class Sink(Protocol):
    def append(self, item: int, /) -> None: ...

    def pop(self, at: int, /) -> int: ...


class Stack:
    def __init__(self) -> None:
        self.items: list[int] = []

    def append(self, x: int) -> None:
        self.items.append(x * 10)

    def pop(self, where: int = 0) -> int:
        return self.items.pop(where)


class Logged:
    def append(self, value: int, /) -> None:
        print("logged", value)

    def pop(self, i: int) -> int:
        return i


box = [1, 2]
sinks: list[Sink] = [box, Stack(), Logged()]
for k in sinks:
    k.append(5)
print(box, [k.pop(0) for k in sinks], box)
