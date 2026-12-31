# error: local_class_multirun_callable.py:11: error: <bound method f.<locals>.C.me> as a value of Callable[[], dyn] is not supported: f.<locals>.C is a class inside f(), which
# a Callable kept by keep() holds a bound method of each call's object
from typing import Callable
KEPT: list[Callable[[], object]] = []
def keep(cb: Callable[[], object]) -> None:
    KEPT.append(cb)
def f() -> None:
    class C:
        def me(self) -> object:
            return 1
    keep(C().me)
f()
f()
print(len(KEPT))
