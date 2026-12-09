# pystachy: dynamic-any
# An enum class held as an Any value gives its __members__, the mappingproxy of its members by
# name that C.__members__ gives in typed code (#1945): its length, names, members and items, as
# getattr() with a default reads it too. A flag member read from it is the class's member, whose
# operators run with Any operands. The program's other | and subscripts of Any values run beside.
from enum import Enum, Flag, IntEnum
from typing import Any


class Color(Enum):
    RED = 1
    GREEN = 2


class Perm(Flag):
    R = 1
    W = 2


class Num(IntEnum):
    ONE = 1
    TWO = 2


C: Any = Color
P: Any = Perm
N: Any = Num
print(len(C.__members__), list(C.__members__), "RED" in C.__members__, C.__members__["GREEN"])
print(list(C.__members__.items()), list(C.__members__.values()), C.__members__)
print(getattr(C, "__members__", None) is None, "W" in getattr(P, "__members__", None))
r: Any = P.__members__["R"]
w: Any = P.__members__["W"]
print(r | w, r & w, Perm.W | r, r in (r | w), r is Perm.R)
print(len(N.__members__), list(N.__members__.keys()), "TWO" in N.__members__)
s: Any = {1, 2}
xs: Any = [10, 20]
k: Any = 3
print(sorted(s | {3}), xs[1], k | 4, Color.__members__ is not None)
