# pystachy: dynamic-any
# A module that opts in and hands a program that does not
# (tests/programs/inference/dynany_callable_kind_unopted.py) Callables of each Python callable
# type as Any values, and the same callables boxed directly.
from typing import Any, Callable


class Counter:
    def __init__(self, step: int) -> None:
        self.step = step

    def bump(self, value: int) -> int:
        return value + self.step


class Faster(Counter):
    def bump(self, value: int) -> int:
        return value + 2 * self.step


def increment(value: int) -> int:
    return value + 1


def adder(step: int) -> Callable[[int], int]:
    def add(value: int) -> int:
        return value + step

    return add


def values() -> dict[str, Any]:
    function: Callable[[int], int] = increment
    closure: Callable[[int], int] = adder(3)
    lam: Callable[[int], int] = lambda value: value - 1
    method: Callable[[int], int] = Counter(1).bump
    inherited: Callable[[int], int] = Faster(1).bump
    builtin: Callable[[str], int] = len
    joiner: Callable[[list[str]], str] = ",".join
    conv: Callable[[str], int] = int
    lower: Callable[[str], str] = str.lower
    out: dict[str, Any] = {"function": function, "closure": closure, "lambda": lam, "method": method,
                           "inherited": inherited, "len": builtin, "join": joiner, "int": conv, "lower": lower}
    out["direct function"] = increment
    out["direct method"] = Counter(5).bump
    out["direct len"] = len
    out["direct str"] = str
    out["three"] = 3
    return out
