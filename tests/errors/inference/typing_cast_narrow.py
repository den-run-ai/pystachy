# error: 'Node' object has no attribute 'leaf'
# typing.cast() checks nothing, so a cast to a derived class leaves the value its own type.
from typing import cast


class Node:
    pass


class Leaf(Node):
    def __init__(self) -> None:
        self.leaf = 1


def f(n: Node) -> int:
    return cast(Leaf, n).leaf


print(f(Leaf()))
