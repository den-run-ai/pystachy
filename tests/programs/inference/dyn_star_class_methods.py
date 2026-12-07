# pystachy: dynamic-any
# Static and class methods called through a class held in Any with *args and **kwargs bind as
# CPython binds them, on the class and on a subclass that inherits them (#1859).
from typing import Any


class K:
    @classmethod
    def make(cls, a: int, b: int) -> int:
        return a * 10 + b

    @staticmethod
    def join(a: str, b: str = "!") -> str:
        return a + b


class J(K):
    pass


k: Any = K
args: Any = (1, 2)
print(k.make(*args))
kw: Any = {"b": 3}
print(k.make(4, **kw))
print(k.join(*["x"]), k.join(*["x", "y"]), k.join("p", **{"b": "q"}))
j: Any = J
print(j.make(*args))
print(j.join(*("z",)))
