# pystachy: dynamic-any
# reversed() and iter() of Any ranges whose count is 2**63 or more, a 64-bit unsigned pattern:
# the first items, from the far end when reversed, without the count's signed overflow.
from typing import Any

lo = -9223372036854775807 - 1
hi = 9223372036854775807
for r in [range(lo, 0), range(lo, 1), range(0, lo, -1), range(lo, hi), range(hi, lo, -3)]:
    a: Any = r
    f = iter(a)
    b = reversed(a)
    print(next(f), next(f), next(b), next(b), next(b))
