# error: list_extend_gen_extra_arg.py:11: error: too many arguments for extend()
# (a generator's items are appended as it yields them, but only for extend() of one argument)
from typing import Iterator


def gen() -> Iterator[int]:
    yield 1


xs: list[int] = []
xs.extend(gen(), print("second"))
