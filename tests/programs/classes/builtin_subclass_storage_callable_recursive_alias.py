# A recursive alias's members are typed where prepare normalizes the program, which reads the
# storage join of the Callable inside it; push's store of a Stack makes that join. The attempt
# that learns it must normalize again: one that kept the members it typed first crashed (#1908)
from typing import Callable


class Stack(list[int]):
    pass


type Tree = int | tuple[Callable[[list[list[int]]], None]] | list[Tree]


def push(xs: list[list[int]]) -> None:
    xs.append(Stack([1, 2]))


def run(t: Tree, box: list[list[int]]) -> None:
    if isinstance(t, tuple):
        t[0](box)


box: list[list[int]] = []
run((push,), box)
print(len(box), box[0], type(box[0]).__name__)
