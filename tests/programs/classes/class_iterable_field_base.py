# A class that declares an Iterable field keeps its base, which declares none (#1404):
# isinstance(), the base's methods and attributes, super().__init__() and a list of the base's
# objects. And a subclass's __init__ takes the interface where its base's Iterable field is
# inside another type.
from typing import Iterable, Optional


class Root:
    kind = "root"

    def __init__(self, tag: str) -> None:
        self.tag = tag

    def name(self) -> str:
        return "root " + self.tag

    def size(self) -> int:
        return 0


class Info(Root):
    span: Iterable[int]

    def __init__(self, tag: str, span: Iterable[int]) -> None:
        super().__init__(tag)
        self.span = span

    def size(self) -> int:
        return len(list(self.span))


class Deep(Info):
    def __init__(self, span: Iterable[int]) -> None:
        super().__init__("deep", span)

    def name(self) -> str:
        return "deep " + Root.name(self)


class Plain(Root):
    pass


class Maybe:
    span: Optional[Iterable[int]]
    rows: list[Iterable[str]]

    def __init__(self) -> None:
        self.span = None
        self.rows = []


class Filled(Maybe):
    def __init__(self, span: Iterable[int], row: Iterable[str]) -> None:
        super().__init__()
        self.span = span
        self.rows.append(row)


a = Info("a", [1, 2])
d = Deep((3, 4, 5))
print(isinstance(a, Root), issubclass(Info, Root), isinstance(d, Info), isinstance(d, Root), isinstance(Plain("p"), Info))
print(type(a).__name__, a.kind, a.tag, a.name(), a.size(), d.name(), d.size(), d.kind)


def show(items: list[Root]) -> None:
    for r in items:
        print(r.name(), r.size(), isinstance(r, Info))
        if isinstance(r, Info):
            print(list(r.span), sum(r.span))


show([a, d, Plain("p"), Root("r")])
f = Filled(range(2), "xy")
g = Filled({7}, ("k",))
print(isinstance(f, Maybe), list(f.span) if f.span is not None else None, [list(r) for r in f.rows], [list(r) for r in g.rows], Maybe().span)
