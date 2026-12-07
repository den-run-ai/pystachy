# pystachy: dynamic-any
# pystachy: python-int
# math.floor(), math.ceil() and math.trunc() of Any values in a module whose ints promote: a
# float's exact integer past 64 bits, and a wide int itself.
import math
from typing import Any

for v in [1e20, -1e20, 2.0**64 + 0.5, 3, 10**30]:
    x: Any = v
    print(math.floor(x), math.ceil(x), math.trunc(x), math.floor(x) + 1)
