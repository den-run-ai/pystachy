# pystachy: dynamic-any
from typing import Any

class Node:
    def __init__(self, val: Any) -> None:
        self.val = val
        self.kids: list[Any] = []

    def add(self, v: Any) -> "Node":
        n = Node(v)
        self.kids.append(n)
        return n

    def walk(self) -> list[Any]:
        out = [self.val]
        for k in self.kids:
            out.extend(k.walk())
        return out


root = Node("r")
a = root.add(1)
a.add(2.5).add(None)
root.add([3])
print(root.walk(), len(root.kids), root.kids[0].val + 1)
