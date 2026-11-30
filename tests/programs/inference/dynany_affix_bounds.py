# pystachy: dynamic-any
# startswith() and endswith() of a str held in Any with a tuple of affixes convert their bounds
# once, before they read the tuple, as CPython does: each bound's __index__() runs once however
# many affixes are tried, and an empty tuple still rejects a bound that is no index.
from typing import Any


class Idx:
    def __init__(self) -> None:
        self.calls = 0

    def __index__(self) -> int:
        self.calls += 1
        return 1


s: Any = "xabc"
i = Idx()
start: Any = i
print(s.startswith(("q", "a"), start), i.calls)
print(s.endswith(("q", "z", "c"), start), i.calls)
print(s.startswith(("q", "x"), start, start), i.calls)
print(s.startswith((), start), i.calls)
for bad in ["bad", 1.5]:
    try:
        print(s.startswith((), bad))
    except TypeError as error:
        print("TypeError", error)
    try:
        print(s.endswith(("c",), None, bad))
    except TypeError as error:
        print("TypeError", error)
print(s.startswith(("a",), None), s.endswith(("b", "c"), 0, None), s.startswith((), None))
