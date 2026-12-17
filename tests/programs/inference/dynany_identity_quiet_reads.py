# pystachy: dynamic-any
# Locals whose objects only number reads see (comparisons, arithmetic, truth tests, index and
# slice bounds) until they are assigned again need no box (Gen.id_live): a copy into one, a last
# observable read and a shared field local across code. Where a later read does observe the
# object (a call, a store, an alias by or or a conditional, a loop's next pass), identities stay
# CPython's.
from typing import Any


class P:
    def __init__(self, pos: int) -> None:
        self.data: bytes = b" " * 3000
        self.pos = pos
        self.x = 2.5


kept: list[Any] = []


def same(label: str, a: Any, b: Any) -> None:
    print(label, a is b, a == b)


def poke() -> None:
    kept.append(len(kept))


def copy_then_observe(p: P) -> None:
    start = p.pos
    i = start
    n = len(p.data)
    if i < n and p.data[i] == 32 and p.data[start:i + 1] != b"":
        same("copy observed", i, start)
        same("copy and field", i, p.pos)


def copy_then_rebind(p: P) -> None:
    start = p.pos
    i = start
    first = i
    i += 1
    same("start and field", start, p.pos)
    same("rebound", i, p.pos)
    print("span", i - first, p.data[first:i])


def store_then_numbers(p: P) -> None:
    i = p.pos + 1000
    p.pos = i
    total = 0
    while total < 3 and i > 0:
        total += 1
    a = p.pos
    same("field after store", a, p.pos)
    print("numbers", i - a, total)


def store_then_observe(p: P) -> None:
    i = p.pos + 1000
    p.pos = i
    if i > 0:
        same("stored and local", i, p.pos)


def argument_then_numbers(p: P) -> None:
    i = p.pos + 5
    kept.append(i)
    if i > 0:
        print("argument", kept[-1] == i)
    same("kept twice", kept[-1], kept[-1])


def argument_then_observe(p: P) -> None:
    i = p.pos + 5
    kept.append(i)
    same("argument observed", kept[-1], i)


def field_local_across_call(p: P) -> None:
    start = p.pos
    n = len(p.data)
    poke()
    p.pos = start + 1
    print("across call", start < n, start - p.pos)


def field_local_observed_across_call(p: P) -> None:
    start = p.pos
    poke()
    old = start
    p.pos = start + 1
    kept.append(old)
    same("old field object", kept[-1], start)


def alias_by_or(p: P) -> None:
    i = p.pos
    j = i or 5
    same("or alias", j, p.pos)


def alias_by_conditional(p: P) -> None:
    i = p.pos
    j = i if i > 0 else -1
    same("conditional alias", j, p.pos)


def loop_alias(p: P) -> None:
    i = p.pos
    last = i
    k = 0
    while k < 3:
        if k == 2:
            same("loop alias", last, i)
        last = i
        k += 1


def loop_rebind(p: P) -> None:
    i = p.pos + 1000
    prev = i
    k = 0
    while k < 3:
        if k > 0:
            same("previous", prev, i)
        prev = i
        i = i + 0
        k += 1


def float_copies(p: P) -> None:
    f = p.x
    g = f
    if g > 1.0:
        same("float copy", g, p.x)
    h = f
    h += 1.0
    same("float rebound", h, p.x)


for pos in [1000, 2999]:
    copy_then_observe(P(pos))
    copy_then_rebind(P(pos))
    store_then_numbers(P(pos))
    store_then_observe(P(pos))
    argument_then_numbers(P(pos))
    argument_then_observe(P(pos))
    field_local_across_call(P(pos))
    field_local_observed_across_call(P(pos))
    alias_by_or(P(pos))
    alias_by_conditional(P(pos))
    loop_alias(P(pos))
    loop_rebind(P(pos))
    float_copies(P(pos))
