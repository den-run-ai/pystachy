# error: mapping pattern keys that are dotted names are not supported; use a literal key
# CPython: map. CPython checks such keys for duplicates where it matches them
import enum


class K(enum.Enum):
    A = "a"


def f(v: dict[K, int]) -> str:
    match v:
        case {K.A: x}:
            return "map"
    return "no"


print(f({K.A: 1}))
