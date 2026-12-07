# pystachy: dynamic-any
# In a module that opts in to dynamic Any, isinstance() takes as its second argument an Any value
# that holds a class: type(x) of a number, a str or an object, a class stored in a list of Any
# values, or a parameter annotated Any. A value that holds no class raises CPython's TypeError
from typing import Any


class Shape:
    pass


class Square(Shape):
    pass


def check(x: Shape, k: Any) -> bool:
    return isinstance(x, k)


k = type(1j)
print(isinstance(2j, k), isinstance(2, k), isinstance(2j, type(3)))
kinds: list[Any] = [int, str, Shape, Square]
print([isinstance(5, c) for c in kinds], [isinstance("s", c) for c in kinds])
print([isinstance(Square(), c) for c in kinds], [isinstance(Shape(), c) for c in kinds])
print(check(Square(), Shape), check(Shape(), Square), check(Square(), int), isinstance(True, kinds[0]))
t: Any = type(Square())
print(isinstance(Square(), t), isinstance(Shape(), t), t is Square)
for bad in [3, "int", None]:
    try:
        print(isinstance(3, bad))
    except TypeError as e:
        print("TypeError:", e)
