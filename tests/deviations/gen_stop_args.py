# Documented deviation: the StopIteration that next(), send() or throw() raises as a generator
# returns a value that no object value holds here (an object of an exception class of the
# program's, of a class deriving from a builtin container, ...) has args and a value that raise
# NotImplementedError where they are read; CPython's are (value,) and the value. Other values are
# CPython's (tests/programs/exceptions/exc_args_gen_stop.py).
from collections.abc import Generator


class Failure(Exception):
    pass


def failing() -> Generator[int, None, Failure]:
    yield 1
    return Failure("kept")


g = failing()
next(g)
try:
    next(g)
except StopIteration as e:
    try:
        print(e.args)
    except NotImplementedError as n:
        print("args NotImplementedError:", n)
    try:
        print(e.value)
    except NotImplementedError as n:
        print("value NotImplementedError:", n)
