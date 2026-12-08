# pystachy: dynamic-any
# isinstance() of an Any value and a class held as a value (an Any variable, an item of a list[Any],
# type() of another value, a class object, a conditional expression), as issubclass() of its type
# answers: both arguments evaluated in order, before a value that is no class raises TypeError
from collections import deque
from typing import Any, NamedTuple

log: list[str] = []


class P:
    pass


class Q(P):
    pass


class NT(NamedTuple):
    a: int


def fn() -> int:
    return 1


def f(v: Any) -> Any:
    log.append(f"f {type(v).__name__}")
    return v


def main() -> None:
    xs: list[Any] = [1, True, "a", 2.5, None, P(), Q(), [1], {"a": 1}, (1, 2), NT(1), fn, P, range(2), 1j, deque([1])]
    ks: list[Any] = [int, bool, str, float, type(None), P, Q, list, dict, tuple, NT, object, type, range, complex, deque]
    for x in xs:
        print("".join("T" if isinstance(x, k) else "." for k in ks), type(x).__name__)
    y: Any = Q()
    k: Any = type(y)
    tp: type[P] = Q
    for x in xs:
        print(isinstance(x, k), isinstance(x, type(y)), isinstance(x, tp), isinstance(x, type(x)), isinstance(x, ks[5] if x else ks[0]), end=" | ")
    print()
    for bad in [5, None, "s", fn, [int], P()]:
        log.clear()
        try:
            print(isinstance(f(xs[0]), f(bad)))
        except TypeError as e:
            print("TypeError", e, log)
    log.clear()
    print(isinstance(f(y), f(k)), log)


main()
