# pystachy: dynamic-any
# type() of a flag member, a pseudo-member that combines members too, is its flag class as a
# value, the _FlagType object that the class's name gives (#1932): typed and held in Any
from enum import Enum, Flag
from typing import Any


class Perm(Flag):
    R = 4
    W = 2
    X = 1


u = type(Perm.R | Perm.W)
print(u is Perm, u == Perm, issubclass(u, Flag), issubclass(u, Enum), repr(u), u(6))
print(type(Perm.R) is type(Perm.R | Perm.X), Perm.W.__class__ is Perm)

x: Any = Perm.R | Perm.X
v = type(x)
print(v is Perm, v == Perm, issubclass(v, Flag), repr(v), v(2), v.__name__)
