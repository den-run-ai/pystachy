# A class nested in a class body whose __init__ has unannotated parameters, a class template,
# is made through its outer class as CPython reads it there: Outer.Inner(...), self.Inner(...),
# cls.Inner(...), also through a class deriving from the outer one, a template outer class and
# another module; its objects keep its names, and hasattr() and a literal getattr() find it.
import nested_support.trees as trees
from nested_support.trees import Tree as Imported


class Tree:
    class Node:
        def __init__(self, v):
            self.v = v
            self.kids = []

        def size(self) -> int:
            return 1 + sum(k.size() for k in self.kids)

    def __init__(self) -> None:
        self.root = Tree.Node(0)

    def add(self, v: int) -> "Tree.Node":
        n = self.Node(v)
        self.root.kids.append(n)
        return n

    @classmethod
    def leaf(cls, v: int) -> "Tree.Node":
        return cls.Node(v)

    @staticmethod
    def label(s: str) -> str:
        return Tree.Node(s).v + "!"


class Forest(Tree):
    def grow(self) -> int:
        self.add(5).kids.append(self.Node(6))
        return self.root.size()


class Box:
    class Item:
        def __init__(self, v):
            self.v = v

    def __init__(self, label):
        self.label = label
        self.item = self.Item(len(label))


t = Tree()
t.add(1)
t.add(2)
print([k.v for k in t.root.kids], t.root.size(), type(t.root).__name__, Tree.leaf(3).v, Tree.label("x"))
print(Tree.Node.__qualname__, Tree.Node.__name__, Tree.Node.__module__, type(Tree.Node("s")).__qualname__)
f = Forest()
print(f.grow(), Forest.leaf(7).v, Forest.Node(8).v, isinstance(f.root, Tree.Node), hasattr(t, "Node"), hasattr(t, "Leaf"))
print(getattr(t, "Node")(9).v, Box("abc").item.v, Box([1, 2]).label, Box.Item(2.5).v)
print(trees.Tree.Node(1).v, Imported.Node("y").v, type(Imported.Node(0)).__qualname__)
