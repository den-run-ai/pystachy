# pystachy: dynamic-any
# type(x), its __module__ and __qualname__, type identity and a class template's isinstance() of
# Any values, which their boxes' types answer: classes boxed before and after the code that asks
# is compiled, a nested class, a template's specializations, a subclass and builtin types
from typing import Any


def describe(what: str, x: Any) -> None:
    t = type(x)
    print(what, t.__name__, type(x).__module__, type(x).__qualname__, t is type(x))


def same(a: Any, b: Any) -> bool:
    return type(a) is type(b)


def boxes(x: Any) -> bool:
    return isinstance(x, Box)


class Box:
    def __init__(self, v):
        self.v = v


class Plain:
    pass


class Derived(Plain):
    pass


class Outer:
    class Inner:
        pass


describe("box int", Box(1))
describe("box str", Box("s"))
describe("plain", Plain())
describe("derived", Derived())
describe("inner", Outer.Inner())
describe("int", 3)
describe("list", [1])
describe("none", None)
print(same(Box(1), Box("s")), same(Box(1), Box(2)), same(Plain(), Derived()), same(Plain(), Plain()))
print(same(1, True), same(1, 2), same([1], [2]), same(Box(1), 1), same(None, None))
print(boxes(Box(1)), boxes(Box("s")), boxes(Plain()), boxes(5), boxes(None))


class Late:
    pass


describe("late", Late())
print(same(Late(), Late()), same(Late(), Plain()), same(Box(2.5), Box(1)), boxes(Box(2.5)), boxes(Late()))
