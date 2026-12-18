# A finished generator holds none of its locals, as CPython's finished frame holds none, though
# the generator object is still bound (#2148: its locals are not kept to its end), nor the value
# it yielded last (tools/test_typed_ir_compile.py checks that its frame's word is cleared). A
# binding of a generator is not kept to its function's end: one that raised, was closed, was
# thrown into or was sent a value may hold what CPython's frame has dropped (the test checks it)
import gc
import weakref
from collections.abc import Generator, Iterator


class Node:
    pass


refs: list[weakref.ref[Node]] = []


def gen() -> Iterator[int]:
    a = Node()
    refs.append(weakref.ref(a))
    yield 1
    yield 2


def churn() -> int:
    junk = [Node() for i in range(1000)]
    gc.collect()
    return len(junk)


def nodes() -> Iterator[Node]:
    for k in range(2):
        yield Node()


def last() -> None:
    g = nodes()
    n = 0
    for x in g:
        n += 1
    del x
    print("last", n, next(g, None) is None)


def run() -> None:
    g = gen()
    print(next(g), next(g), next(g, 0))
    n = churn()
    print("finished", refs[0]() is None, n)


def raising() -> Iterator[Node]:
    yield Node()
    raise ValueError("raised")


def waiting() -> Iterator[Node]:
    yield Node()
    yield Node()


def echo() -> Generator[int, Node, None]:
    n = 0
    while True:
        got = yield n
        n += 1 if got is not None else 0


def failed() -> None:
    here = Node()
    seen: list[weakref.ref[Node]] = []
    g = raising()
    try:
        for x in g:
            seen.append(weakref.ref(x))
    except ValueError as e:
        print("raised", e)
    del x
    c = waiting()
    seen.append(weakref.ref(next(c)))
    c.close()
    t = waiting()
    seen.append(weakref.ref(next(t)))
    try:
        t.throw(ValueError("thrown"))
    except ValueError as e:
        print("thrown", e)
    s = echo()
    next(s)
    sent = Node()
    seen.append(weakref.ref(sent))
    print("sent", s.send(sent))
    del sent
    s.close()
    print("failed", len(seen), churn(), here is not None)


run()
last()
failed()
