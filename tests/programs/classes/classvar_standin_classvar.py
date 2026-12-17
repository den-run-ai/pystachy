# a ClassVar holding a stand-in for a C function is called through self without binding: rejected
# as reading a function through an object before the fix (#2117)
import bisect
from typing import Callable, ClassVar


class Index:
    locate: ClassVar[Callable[[list[int], int], int]] = bisect.bisect_left

    def __init__(self, keys: list[int]) -> None:
        self.keys = sorted(keys)

    def find(self, k: int) -> int:
        return self.locate(self.keys, k)


print(Index([5, 1, 3]).find(3), Index([5, 1, 3]).find(4))
