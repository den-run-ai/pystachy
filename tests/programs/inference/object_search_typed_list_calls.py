# An object value from a call, a method, a template, a conditional expression or "or", searched
# for in a typed list by index(), count() and remove() (#2052): compared with each item, not
# converted to the item type. A list of union items read it as the union and crashed
from typing import TypeVar

T = TypeVar("T")
objs: list[object] = ["2", 2.0, True, None]


def get(i: int) -> object:
    return objs[i]


def same(x: T) -> T:
    return x


class Holder:
    def __init__(self) -> None:
        self.v: object = "a"

    def value(self) -> object:
        return self.v


h = Holder()
xs = [0, 1, 2, 3]
for i in range(len(objs)):
    print(xs.count(get(i)), get(i) in xs)
    try:
        print(xs.index(get(i), 0, -1))
    except ValueError as error:
        print("ValueError", error)
flag = len(objs) > 2
print(xs.count(objs[0] if flag else objs[1]), xs.count(objs[3] or objs[2]), xs.count(same(objs[1])))
mixed: list[int | str] = [1, "a", 2]
print(mixed.count(h.value()), mixed.index(get(1)), mixed.count(get(3)))
try:
    mixed.remove(get(0))
except ValueError as error:
    print("ValueError", error)
mixed.remove(get(2))
print(mixed)
