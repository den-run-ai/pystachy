# error: unsupported call math.fsum(list[dyn])
# pystachy: dynamic-any
# A generator expression of an opted-in caller's Any items in a module that compiles Any
# statically: its items would be made a list before fsum() takes them, where CPython takes each as
# it comes (the generator would print "after" before the TypeError), so it stays unsupported
from typing import Any, Iterator

import typedreduce


def gen() -> Iterator[Any]:
    yield 2
    yield "x"
    print("after")


print(typedreduce.total_items(gen()))
