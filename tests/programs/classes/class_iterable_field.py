# A class body's field annotated Iterable[X] holds any iterable of X items (#1404): the object
# itself, not a copy, whatever its type, and the class is no template.
import itertools
from typing import Iterable, Iterator


class Info:
    line = 0
    message = ""
    span: Iterable[int]
    parent: "Info | None" = None

    def __init__(self, line: int, message: str, *, span: Iterable[int] | None = None, parent: "Info | None" = None) -> None:
        self.line = line
        self.message = message
        self.span = span or [line]
        self.parent = parent

    def lines(self) -> list[int]:
        return list(self.span)


class Watcher:
    def __init__(self, keep: bool) -> None:
        self.keep = keep
        self.seen: list[Info] = []

    def on(self, info: Info) -> bool:
        if self.keep:
            self.seen.append(info)
        return self.keep


class Errors:
    def __init__(self) -> None:
        self.infos: list[Info] = []
        self.watchers: list[Watcher] = []

    def report(self, line: int, message: str, span: Iterable[int] | None = None) -> Info:
        info = Info(line, message, span=span, parent=self.infos[-1] if self.infos else None)
        for w in self.watchers:
            w.on(info)
        self.infos.append(info)
        return info


class Bag:
    def __init__(self, n: int) -> None:
        self.n = n

    def __iter__(self) -> Iterator[int]:
        return iter(range(self.n, 0, -1))


def squares(n: int) -> Iterator[int]:
    for i in range(n):
        print("square", i)
        yield i * i


e = Errors()
w = Watcher(True)
e.watchers.append(w)
e.watchers.append(Watcher(False))
live = [4, 5]
empty: list[int] = []
e.report(1, "none")
e.report(2, "list", live)
e.report(3, "tuple", (7, 8, 9))
e.report(4, "range", range(2, 5))
e.report(5, "dict", {3: "a", 1: "b"})
e.report(6, "set", {9})
e.report(7, "object", Bag(3))
e.report(8, "empty list", empty)
e.report(9, "empty range", range(0))
e.report(10, "keys", {4: 4}.keys())
for i in e.infos:
    print(i.line, i.message, i.lines(), sorted(i.span), sum(i.span), i.parent.line if i.parent else None)
print(len(w.seen), len(e.watchers[1].seen))
live.append(6)
print(e.infos[1].lines(), e.infos[1].span is live, e.infos[2].span is live)
print(bool(e.infos[0].span), 5 in e.infos[1].span, 50 in e.infos[1].span)
print(e.infos[1].span, e.infos[2].span, repr(e.infos[3].span), f"{e.infos[1].span}")
c = e.report(11, "chain", itertools.chain([1], [2, 3]))
print(c.lines(), c.lines())
g = e.report(12, "generator", squares(3))
print("made")
print(g.lines(), g.lines())
copy = Info(13, "copy", span=e.infos[1].span)
print(copy.span is live, copy.lines())
copy.span = (1, 2)
print(copy.lines(), e.infos[1].lines())
copy.span = e.infos[2].span
print(copy.span is e.infos[2].span, copy.lines())
total = 0
for x in e.infos[3].span:
    total += x
print(total, [x * 2 for x in e.infos[3].span], max(e.infos[2].span))
