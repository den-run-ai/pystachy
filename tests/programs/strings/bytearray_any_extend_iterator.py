# pystachy: dynamic-any
# A bytearray's extend() of an iterator held in Any acquires the iterator once, as CPython's does:
# the iterator's __iter__() runs once, even where a second call would raise or move its cursor,
# its items are taken as CPython's are (an int, a bool, an object's __index__()), and an item
# that is no byte leaves the bytearray unchanged.
from typing import Any


class Once:
    def __init__(self, items: list[Any]) -> None:
        self.calls = 0
        self.items = items

    def __iter__(self) -> "Once":
        self.calls += 1
        print("iter", self.calls)
        if self.calls > 1:
            raise RuntimeError("second __iter__")
        return self

    def __next__(self) -> Any:
        if len(self.items) == 0:
            raise StopIteration
        return self.items.pop(0)


class Skips:
    # each __iter__() moves the cursor past one item
    def __init__(self) -> None:
        self.items = [33, 66, 67]

    def __iter__(self) -> "Skips":
        print("skip", self.items.pop(0))
        return self

    def __next__(self) -> int:
        if len(self.items) == 0:
            raise StopIteration
        return self.items.pop(0)


class Fresh:
    # an iterable whose __iter__() hands a new generator each time
    def __iter__(self) -> Any:
        print("fresh")
        return (c for c in [70, 71])


class Idx:
    def __index__(self) -> int:
        return 90


def extend(b: bytearray, x: Any) -> None:
    try:
        b.extend(x)
        print("extend", b)
    except (TypeError, ValueError, RuntimeError) as e:
        print("extend", type(e).__name__, e, b)


extend(bytearray(b"!"), Once([65, 66]))
extend(bytearray(b"!"), Skips())
extend(bytearray(b"!"), Fresh())
extend(bytearray(b"!"), Once([65, "x", 66]))
extend(bytearray(b"!"), Once([65, 300]))
extend(bytearray(b"!"), iter([72, 73]))
extend(bytearray(), iter([Idx(), True, False, 7]))
extend(bytearray(b"!"), iter([1, 2.5]))
extend(bytearray(b"!"), iter([1, None]))
