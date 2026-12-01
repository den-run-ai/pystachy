# pystachy: dynamic-any
# dir() of an Any value: the names of its exact class, as typed code lists them (a field __init__
# may leave unassigned where it is set), or of its builtin type; and a loop over them that reads
# each by getattr(), whose names are then known only at run time
from typing import Any

class A:
    kind = "a"

    def __init__(self, full: bool) -> None:
        self.x = 1
        if full:
            self.extra = "e"

    def m(self) -> int:
        return 1

class B(A):
    def n(self) -> int:
        return 2

def public(o: Any) -> list[str]:
    return [n for n in dir(o) if not n.startswith("_")]

def main() -> None:
    for o in [A(True), A(False), B(True)]:
        held: Any = o
        print(public(held))
        for n in dir(held):
            if not n.startswith("_") and not callable(getattr(held, n)):
                print("  ", n, getattr(held, n))
    vals: list[Any] = [3, "s", [1], {"k": 1}, (1, 2), None, True, 1.5]
    for v in vals:
        print(type(v).__name__, len(dir(v)), public(v)[:4])

main()
