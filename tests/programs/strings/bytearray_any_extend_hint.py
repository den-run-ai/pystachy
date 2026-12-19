# pystachy: dynamic-any
# bytearray.extend() of an Any iterable takes its length hint once it has the iterator and
# before it takes an item, as CPython's PyObject_LengthHint() does: the class's __len__(),
# whose TypeError is declined and whose other errors propagate with nothing appended, else its
# __length_hint__(), whose result must be a non-negative int. Both are looked up on the class: an
# object's own attribute of either name is not called. Builtin iterables keep their items.
from typing import Any, Callable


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


def refuse() -> int:
    print("instance attribute called")
    raise ValueError("instance hint")


class OwnAttributes:
    def __init__(self) -> None:
        self.__length_hint__: Callable[[], int] = refuse
        self.__len__: Callable[[], int] = refuse

    def __iter__(self):
        return iter([77, 78])


class OwnAttributeHint:
    def __init__(self) -> None:
        self.__length_hint__: Callable[[], int] = refuse

    def __iter__(self):
        return iter([79])

    def __length_hint__(self) -> int:
        print("class hint")
        return 1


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
run(OwnAttributes())
run(OwnAttributeHint())
run(gen())
run(iter([72, 73]))
run(range(74, 76))
run({76: 1}.keys())
