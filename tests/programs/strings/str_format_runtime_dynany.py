# pystachy: dynamic-any
# str.format() of run-time format strings in a module that compiles Any as dynamic values: Any
# arguments format as the values they hold, a class's own __format__, __str__ and __repr__ too
from typing import Any


class P:
    def __init__(self, x):
        self.x = x

    def __format__(self, spec):
        return f"P<{self.x}|{spec}>"

    def __repr__(self):
        return f"P({self.x})"


def render(fmt: str, *values: Any, **named: Any) -> str:
    return fmt.format(*values, **named)


print(render("{} {!r} {:>4}", "x", "x", 7))
print(render("{0} {0!r} {n:.2f}", P(1), n=2.5))
print(render("{:{w}}|{!a}", "ab", "é", w=5))
try:
    print(render("{} {}", 1))
except IndexError as e:
    print("IndexError:", e)
