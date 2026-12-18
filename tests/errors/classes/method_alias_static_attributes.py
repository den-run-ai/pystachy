# error: cannot infer the type of class attribute '__static_attributes__'; annotate it (__static_attributes__: T = ...)
# CPython 3.13's class body ends by storing __static_attributes__, the tuple of the names its
# methods assign through self: ('x',), which is not callable (False).
class C:
    def __init__(self) -> None:
        self.x = 1

    def read(self) -> int:
        return self.x

    __static_attributes__ = read


c = C()
print(callable(c.__static_attributes__))
print(c.read())
