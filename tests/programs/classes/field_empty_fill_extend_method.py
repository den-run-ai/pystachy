# A method reads its object's field given [] before extending it with the same-named annotated
# field of another class: that field's type types it (#118)
class Node:
    def __init__(self, name: str) -> None:
        self.name = name
        self.children: list[str] = []


class Flat:
    def __init__(self) -> None:
        self.children = []

    def take(self, n: Node) -> int:
        if len(self.children) > 2:
            return 0
        self.children.extend(n.children)
        return len(self.children)


n = Node("a")
n.children.append("b")
f = Flat()
print(f.take(n), f.children)
