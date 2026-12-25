# pystachy: dynamic-any
# list() of an Any value rejects a __length_hint__ result that is statically not an int.
# Only a TypeError raised by the call is ignored; one about its result is not.
from typing import Any


class Index:
    pass


class HintStr:
    def __iter__(self):
        return iter([1])

    def __length_hint__(self) -> str:
        print("str hint")
        return "2"


class HintFloat:
    def __iter__(self):
        return iter([2])

    def __length_hint__(self) -> float:
        print("float hint")
        return 2.0


class HintObject:
    def __iter__(self):
        return iter([3])

    def __length_hint__(self) -> Index:
        print("object hint")
        return Index()


class HintRaises:
    def __iter__(self):
        return iter([4])

    def __length_hint__(self) -> int:
        print("raising hint")
        raise TypeError("declined")


class HintInt:
    def __iter__(self):
        return iter([5])

    def __length_hint__(self) -> int:
        print("int hint")
        return 1


def run(x: Any) -> None:
    try:
        print(list(x))
    except TypeError as e:
        print("TypeError", e)


run(HintStr())
run(HintFloat())
run(HintObject())
run(HintRaises())
run(HintInt())
