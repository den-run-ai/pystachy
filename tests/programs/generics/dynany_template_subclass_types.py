# pystachy: dynamic-any
# The class objects of a class template's subclasses, held as Any values: issubclass() between
# them, identity and equality, also of templates another module defines.
from typing import Any
from templateshapes import Shape, Square


class Box:
    def __init__(self, v):
        self.v = v


class Sub(Box):
    pass


def check(name: str, x: Any, y: Any) -> None:
    kx: Any = type(x)
    ky: Any = type(y)
    print(name, issubclass(kx, ky), issubclass(ky, kx), kx is ky, kx == ky)


check("sub/box", Sub(1), Box(2))
check("box/sub", Box(1), Sub(2))
check("sub/sub", Sub(1), Sub("a"))
check("square/shape", Square(1), Shape(2))
check("shape/square", Shape(1), Square(2))
check("square/box", Square(1), Box(2))
s: Any = Square(3)
print(isinstance(s, Shape), isinstance(s, Square), issubclass(type(s), Shape), isinstance(s, (Box, Shape)),
      isinstance(s, Box))
