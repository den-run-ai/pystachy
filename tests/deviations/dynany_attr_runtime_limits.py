# pystachy: dynamic-any
# A name only the run time knows, through Any, keeps the literal name's limits: setattr() of a
# name the object's class does not have raises AttributeError (its native layout is fixed), where
# CPython adds the attribute; and hasattr() of a class object for a name none of the program's
# classes has raises NotImplementedError, where CPython also finds type's own names (mro)
from typing import Any


class Box:
    def __init__(self) -> None:
        self.value = 1


def names(*ns: str) -> list[str]:
    return list(ns)


def main() -> None:
    b: Any = Box()
    for name in names("value", "extra"):
        try:
            setattr(b, name, 2)
            print(name, getattr(b, name))
        except AttributeError as e:
            print("AttributeError", e)
    cls: Any = Box
    for name in names("value", "mro"):
        try:
            print(name, hasattr(cls, name))
        except NotImplementedError as e:
            print("NotImplementedError", e)


main()
