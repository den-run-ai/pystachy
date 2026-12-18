# pystachy: dynamic-any
# A class value held in Any whose methods do not compile (Broken's __str__ adds an int to a str)
# is never constructed here: the program compiles and runs as it did before classes with methods
# could be constructed through Any, and Broken's methods stay uncompiled.
from typing import Any
from trialmods import Broken, Subtract


def f(go: bool) -> None:
    C: Any = Broken
    if go:
        print(C(1))
    v: Any = 5
    w: Any = "s"
    print(v, w, str(v), repr(w))
    print(v + v, v == w, [v, w].index(w), hash(v) == hash(5))
    s: Any = Subtract
    print(s.sub(5, 3))


f(False)
