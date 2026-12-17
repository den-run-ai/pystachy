from typing import NewType, TypeVar, Union

T = TypeVar("T")


class Node:
    def __init__(self, n: int) -> None:
        self.n = n


class Leaf(Node):
    pass


Part = Union["Node", "Leaf"]
Num = int
Count = NewType("Count", int)
