# pystachy: dynamic-any
# math.fsum() and math.prod() of a generator expression over a generator call, in a function that
# has a try statement before, after or around the call. The compiler types the expression in a dry
# run whose loop owns the generator and so has a landing block of its own; a check built under it
# left a raise block keyed by that block, which is dropped with the run, and such a function
# failed to compile (a KeyError in eh_ir).
import math
from typing import Iterator


def ints(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * 3


def before() -> None:
    try:
        print(int("7"))
    except ValueError as e:
        print("ValueError", e)
    print(math.fsum(x for x in ints(4)))


def after() -> None:
    print(math.prod(x + 1 for x in ints(4)))
    try:
        print(int("x"))
    except ValueError as e:
        print("ValueError", e)


def around() -> None:
    try:
        print(math.fsum(x for x in ints(3)))
        print(int("y"))
    except ValueError as e:
        print("ValueError", e)


def nested() -> None:
    try:
        try:
            print(math.prod(x + 2 for x in ints(2)))
        finally:
            print("finally")
        print(math.fsum(x / 0 for x in ints(2)))
    except ZeroDivisionError as e:
        print("ZeroDivisionError", e)


before()
after()
around()
nested()
print(math.fsum(x for x in ints(5)))
try:
    print(int("z"))
except ValueError as e:
    print("ValueError", e)
