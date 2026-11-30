# A generator's calls of a function that returns its *args (#1783): each call's tuple is its own.
# A call outside a generator may make the tuple in its frame (Gen.stack_tuple), which the callee
# copies before keeping where runtime.c's pys_on_stack finds it; a generator's frame is on the heap.
from typing import Iterator


def capture(*args: int) -> tuple[int, int]:
    return args


def pairs(n: int) -> Iterator[tuple[int, int]]:
    for i in range(n):
        yield capture(i, i + 10)


print(list(pairs(3)))
