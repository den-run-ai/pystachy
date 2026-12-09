# pystachy: dynamic-any
# Operators on Any values in a program that boxes a Flag member (#1939): lib's Enum and Flag,
# and enum classes without members, have no objects of their own, so their methods (Flag's
# read _flag_type_, which only a class with members has) are no dispatcher case: in, |, &, ^
# and ~ on a Flag member, on a list or str, and on an Enum member (TypeError) match CPython
from enum import Enum, Flag
from typing import Any


class Perm(Flag):
    R = 4
    W = 2
    X = 1


class Shade(Enum):
    DARK = 1


class Base(Enum):
    # (an enum class without members whose subclass has them: its methods are the members')
    def __or__(self, o: object) -> str:
        return "or " + self.name

    def __contains__(self, o: object) -> bool:
        return o == 1


class Tone(Base):
    LOW = 1


p: Any = Perm.R
w: Any = Perm.W
q: Any = [1, 2]
t: Any = "abc"
s: Any = Shade.DARK
n: Any = Tone.LOW
print(1 in q, 3 in q, "b" in t, Perm.R in p, Perm.W in p, p in (p | w))
print(p | w, p & w, p ^ w, ~p, (p | w) & w, p | Perm.X)
print(q + [3], t * 2, n | n, 1 in n, 2 in n)
for e in ["in", "|", "&", "^", "~"]:
    try:
        if e == "in":
            print(Shade.DARK in s)
        elif e == "|":
            print(s | s)
        elif e == "&":
            print(s & p)
        elif e == "^":
            print(1 ^ s)
        else:
            print(~s)
    except TypeError as x:
        print("TypeError", x)
