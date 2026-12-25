# pystachy: dynamic-any
# pystachy: python-int
# prod() in a module that compiles Any statically keeps an opted-in caller's start past 64 bits
# whole when its items are Any values, as CPython multiplies them
from typing import Any

import typedreduce

xs: list[Any] = [2]
print(typedreduce.product_from(xs, 2 ** 80))
print(typedreduce.product_from(xs, -(2 ** 70)))
none: list[Any] = []
print(typedreduce.product_from(none, 2 ** 64))
ys: list[Any] = [2 ** 40, 0.5]
print(typedreduce.product_from(ys, 2 ** 65))
