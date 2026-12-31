# error: local_class_multirun_any_dict.py:8: error: f.<locals>.C as a value of Any is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a
# an Any value holds an object of each call's class: False
# pystachy: dynamic-any
from typing import Any
def f() -> dict[str, Any]:
    class C:
        pass
    d: dict[str, Any] = {"k": C()}
    return d
print(type(f()["k"]) is type(f()["k"]))
