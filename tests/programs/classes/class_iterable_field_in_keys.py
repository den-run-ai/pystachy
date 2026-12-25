# x in a class body's Iterable field that holds a set or a dict looks x up (#2178): it hashes x
# and asks __eq__ only of the keys with that hash, where a list asks each item.
from typing import Iterable


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        print("Key.__eq__", self.n)
        return isinstance(other, Key) and other.n == self.n

    def __hash__(self) -> int:
        print("Key.__hash__", self.n)
        return self.n % 2


class Box:
    keys: Iterable[Key]

    def __init__(self, keys: Iterable[Key]) -> None:
        self.keys = keys


k1 = Key(1)
k2 = Key(2)
print("set")
box = Box({k1, k2})
print(k1 in box.keys)
print(Key(3) in box.keys)
print(Key(4) not in box.keys)
print("dict")
box = Box({k1: "a", k2: "b"})
print(k2 in box.keys)
print(Key(5) in box.keys)
print("list")
box = Box([k1, k2])
print(k2 in box.keys)
print(Key(1) in box.keys)
print(Key(6) not in box.keys)
