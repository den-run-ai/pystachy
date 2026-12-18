# error: sequence_subclass_list_extend.py:19: error: expected Leaf, got Node (compiling grow(list[Leaf]) for the call at
# A list of a subclass's objects stays the caller's list where it is a Sequence[T] argument, so
# the function may not extend it with objects of T.
from collections.abc import Sequence


class Node:
    def name(self) -> str:
        return "node"


class Leaf(Node):
    def name(self) -> str:
        return "leaf"


def grow(xs: Sequence[Node]) -> int:
    if isinstance(xs, list):
        xs.extend([Node()])
    return len(xs)


leaves = [Leaf()]
print(grow(leaves))
