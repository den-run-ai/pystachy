# pystachy: dynamic-any
# Calling the class of a builtin iterator held in Any raises CPython's TypeError, whatever the
# arguments: those classes make no objects
from typing import Any


def call(t: Any, n: int) -> None:
    try:
        if n == 0:
            t()
        else:
            t(1, 3, 1)
        print("made")
    except TypeError as e:
        print("TypeError", e)


d = {1: 2}
call(type(iter(range(0))), 3)
call(type(iter([1, 2])), 0)
call(type(iter((1, 2))), 1)
call(type(iter("ab")), 0)
call(type(iter(d)), 0)
call(type(iter(d.items())), 1)
call(type(iter({1})), 0)
held: Any = type(iter(range(5)))
try:
    held(1, step=2)
except TypeError as e:
    print("TypeError", e)
print(type(iter(range(2)))  is held)
# other classes held in Any still make objects
call(list, 0)
