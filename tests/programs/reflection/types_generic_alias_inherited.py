# A class inherits __class_getitem__ = classmethod(GenericAlias) from its base, as CPython
# finds the base's classmethod: its subscripts are annotations too, quoted or not, through
# several levels of inheritance and through a module attribute.
from types import GenericAlias

import galias_support.inherited as mod


class Base:
    __class_getitem__ = classmethod(GenericAlias)

    def __init__(self, n: int) -> None:
        self.n = n


class Sub(Base):
    pass


class Deeper(Sub):
    def twice(self) -> int:
        return self.n * 2


def quoted(x: "Sub[int]") -> str:
    return type(x).__name__ + str(x.n)


def plain(x: Sub[str], y: Deeper[int, str]) -> int:
    return x.n + y.twice()


def through(r: mod.Child[bytes]) -> str:
    return r.label


items: list[Sub[int]] = [Sub(1), Deeper(2)]
print(quoted(Sub(1)), plain(Sub(2), Deeper(3)), through(mod.Child("c")), [s.n for s in items])
print(Sub.__name__, isinstance(Deeper(4), Base), type(Deeper(5)).__name__)
