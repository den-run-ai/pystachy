# Documented deviation: reprlib's Repr finds the method that writes a value by the name of its type
# only for the builtin types it has methods of (tuple, list, set, frozenset, dict, deque, str, int),
# which a subclass may override; a method that a subclass of Repr defines for another type's name
# is not looked for, as Pystachy does not look up a method by a name that only the run time knows.
# CPython prints "<C: x>" for the object below, where repr_instance() writes its repr()
from reprlib import Repr


class C:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return "C(%r)" % self.name


class MyRepr(Repr):
    def repr_C(self, obj: C, level: int) -> str:
        return "<C: " + obj.name + ">"

    def repr_int(self, obj: int, level: int) -> str:
        return "<int " + str(obj) + ">"


r = MyRepr()
print(r.repr(C("x")))
print(r.repr([1, 2]))
