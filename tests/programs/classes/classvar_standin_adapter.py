# a default and an instance store of stand-ins for C functions both call unbound; neither raises
# NotImplementedError where the binding cannot compile (#2117)
import bisect
import functools
from typing import Callable


class H:
    find: Callable[[list[int], int], int] = bisect.bisect_left
    fold: Callable[[Callable[[int, int], int], list[int]], int] = functools.reduce


a = H()
b = H()
b.find = bisect.bisect_right
b.fold = functools.reduce
xs = [1, 3, 3, 5]
try:
    print(a.find(xs, 3), b.find(xs, 3))
except NotImplementedError as e:
    print("NotImplementedError", e)
print(a.fold(max, xs), b.fold(min, xs))
