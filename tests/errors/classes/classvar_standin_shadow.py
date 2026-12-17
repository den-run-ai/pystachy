# error: class attribute 'op' of 'A' holds a function (op = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (A.op), or define op with def
# A function of the program's own heapq module (.path) is a Python function, which CPython binds to
# the object, unlike lib/heapq.py's stand-in for its builtin heappush (#2117)
import heapq
from typing import Callable, ClassVar


class A:
    op: ClassVar[Callable[[int], int]] = heapq.heappush


print(A().op(5))
