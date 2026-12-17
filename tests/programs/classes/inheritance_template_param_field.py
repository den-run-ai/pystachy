# A class that a hierarchy's __init__ takes as a parameter is compiled as an ordinary class,
# used or not, so each field of its __init__ needs a type. Its empty list, never filled or
# read, compiles as CPython runs it.
from collections import deque


class Errors:
    def __init__(self) -> None:
        self.order: deque[str] = deque()
        self.pending = []


class Visitor:
    def __init__(self, errors: Errors) -> None:
        self.errors = errors


class Checker(Visitor):
    pass


c = Checker(Errors())
print(type(c.errors).__name__, len(c.errors.order))
