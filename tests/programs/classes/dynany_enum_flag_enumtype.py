# pystachy: dynamic-any
# type() of an enum class is CPython's EnumType for Enum, IntEnum, Flag and IntFlag classes alike
# (#1974): its names, its identity and hash, isinstance() and issubclass(), of classes named and
# held in Any, and a flag class's own behavior through Any beside it
from enum import Enum, EnumMeta, EnumType, Flag, IntEnum, IntFlag
from typing import Any


class Color(Enum):
    RED = 1
    GREEN = 2


class N(IntEnum):
    A = 1


class Perm(Flag):
    R = 1
    W = 2
    RW = 3


class IP(IntFlag):
    X = 1
    Y = 4


def use(k: Any) -> None:
    print(repr(k), len(k), [m.name for m in k], k.__name__, k.__qualname__, k.__module__)
    print(k(1), 1 in k, k(1) in k, bool(k), type(k).__name__)


def main() -> None:
    print(type(Color).__name__, type(N).__name__, type(Perm).__name__, type(IP).__name__)
    print(type(Perm), type(IP) is type(Color), type(Perm) is EnumType, type(Perm) is EnumMeta, type(Perm) == type(N))
    print(isinstance(Perm, EnumType), isinstance(IP, EnumMeta), issubclass(type(Perm), EnumType), issubclass(type(IP), type))
    print(type(Perm).__qualname__, type(Perm).__module__, repr(Perm), repr(IP), repr(Color))
    ks: list[Any] = [Color, N, Perm, IP]
    for k in ks:
        t = type(k)
        print(t.__name__, t is type(Color), t is EnumType, t == EnumMeta, isinstance(k, EnumType), issubclass(t, EnumType), issubclass(t, type))
        print(isinstance(k, type), isinstance(k, type(Color)), isinstance(k, type(Perm)), type(k) is type(ks[3]))
    a: Any = type(Perm)
    b: Any = type(Color)
    print(a is b, a == b, a is EnumType, a.__name__, a)
    seen: dict[Any, int] = {type(Color): 1}
    print(seen[type(Perm)], seen[type(IP)], hash(type(Perm)) == hash(type(Color)), str(type(IP)))
    for k in [Color, Perm]:
        print(repr(k), len(k), type(k).__name__, isinstance(k, EnumType))
    held: list[Any] = [Color, Perm]
    for k in held:
        use(k)
    print(Perm(3), Perm(0), IP(5), IP(8), 3 in Perm, Perm.R | Perm.W in Perm)
    try:
        Perm(8)
    except ValueError as e:
        print("ValueError", e)


main()
