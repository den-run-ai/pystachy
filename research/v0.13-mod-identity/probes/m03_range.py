# pystachy: dynamic-any
from typing import Any


def same(a: Any, b: Any) -> bool:
    return a is b


def test(a: int, b: int, c: int) -> None:
    r = range(a, b, c)
    print(same(r.start, a), same(r.stop, b), same(r.step, c), same(range(b).stop, b), same(range(b).start, 0))
    print(same(r[0], a), same(next(iter(r)), a), same(r[-1], a), same(list(r)[0], a), same(reversed(r).__next__(), a) if False else "-")
    print(same(range(a, b)[0], a), len(r), same(r[1:].stop, b), same(r[:].start, a))
    s: Any = range(a, b, c)
    print(same(s.start, a), same(s.stop, b))


test(int("1000"), int("5000"), int("700"))
test(int("5"), int("100"), int("7"))
test(int("-3000"), int("3000"), int("1000"))
