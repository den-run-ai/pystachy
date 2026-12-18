# A list of a subclass's objects where a parameter is annotated Sequence[Base]: the function
# compiles for that list, which stays the caller's list
from collections.abc import Sequence


class Node:
    def __init__(self) -> None:
        self.seen = 0

    def name(self) -> str:
        return "node"


class Leaf(Node):
    def name(self) -> str:
        return "leaf"


class Tree:
    def __init__(self, kids: Sequence[Node]) -> None:
        self.kids = tuple(kids)
        self.first = kids[0] if len(kids) > 0 else None


def names(xs: Sequence[Node]) -> str:
    for x in xs:
        x.seen += 1
    return " ".join([x.name() for x in xs])


def same(xs: Sequence[Node], ys: Sequence[Node]) -> bool:
    return xs is ys


leaves: list[Leaf] = [Leaf(), Leaf()]
nodes: list[Node] = [Node(), Leaf()]
print(names(leaves), "|", names(nodes), "|", names((Leaf(), Node())), "|", names(tuple(leaves)))
leaves.append(Leaf())
print(names(leaves), [x.seen for x in leaves], same(leaves, leaves), same(nodes, nodes))
t = Tree(leaves)
u = Tree(nodes)
print(len(t.kids), t.first is leaves[0], len(u.kids), u.first is nodes[0], Tree((Leaf(),)).first is None)
