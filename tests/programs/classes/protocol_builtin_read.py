# Discarding a bound method still looks it up. Builtins can supply a real
# method of their own or inherit it from object.
from typing import Protocol


class P(Protocol):
    def count(self, item: int) -> int: ...


def read(p: P) -> None:
    p.__repr__
    try:
        saved = p.count
        print("found")
    except AttributeError as e:
        print(e)


read([1])
read({"k": 1})
read((1, 2))
read("abc")
read({1})
read(b"a")
