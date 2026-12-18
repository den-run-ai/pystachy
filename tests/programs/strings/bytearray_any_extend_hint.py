# pystachy: dynamic-any
# bytearray.extend() of an Any iterable takes its length hint once it has the iterator and
# before it takes an item, as CPython's PyObject_LengthHint() does: the class's __len__(),
# whose TypeError is declined and whose other errors propagate with nothing appended, else its
# __length_hint__(), whose result must be a non-negative int. Builtin iterables keep their items.
from typing import Any


class LenFails:
    def __iter__(self):
        print("iter")
        return iter([65, 66])

    def __len__(self) -> int:
        print("len")
        raise ValueError("length failed")


class LenDeclines:
    def __iter__(self):
        return iter([67])

    def __len__(self) -> int:
        raise TypeError("declined")


class LenNegative:
    def __iter__(self):
        return iter([67])

    def __len__(self) -> int:
        return -1


class Hint:
    def __iter__(self):
        print("iter")
        return iter([68, 69])

    def __length_hint__(self) -> int:
        print("hint")
        return 2


class HintNegative:
    def __iter__(self):
        return iter([70])

    def __length_hint__(self) -> int:
        return -1


class HintStr:
    def __iter__(self):
        return iter([70])

    def __length_hint__(self) -> str:
        return "2"


class HintDeclines:
    def __iter__(self):
        return iter([71])

    def __length_hint__(self) -> int:
        raise TypeError("declined")


def gen():
    yield 65
    yield 66


def run(x: Any) -> None:
    b = bytearray(b"z")
    try:
        b.extend(x)
    except Exception as e:
        print(type(e).__name__, e)
    print(b)


run(LenFails())
run(LenDeclines())
run(LenNegative())
run(Hint())
run(HintNegative())
run(HintStr())
run(HintDeclines())
run(gen())
run(iter([72, 73]))
run(range(74, 76))
run({76: 1}.keys())
