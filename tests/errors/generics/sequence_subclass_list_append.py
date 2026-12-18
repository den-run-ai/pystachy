# error: sequence_subclass_list_append.py:15: error: expected D, got B (compiling grow(list[D]) for the call at
# CPython prints 2: the function adds a base class's object to the caller's list of a subclass's
from collections.abc import Sequence


class B:
    pass


class D(B):
    pass


def grow(xs: Sequence[B]) -> int:
    xs.append(B())
    return len(xs)


ds: list[D] = [D()]
print(grow(ds))
