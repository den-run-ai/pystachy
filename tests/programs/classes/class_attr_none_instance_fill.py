# A class attribute bound to None without an annotation that only its objects' stores fill, with
# values guess does not type (an unannotated parameter, another object): the first store the
# program compiles types it, as it types a field that __init__ sets to None. Objects that store
# nothing, subclasses and the class itself read None.
class Node:
    owner = None
    nxt = None

    def __init__(self, owner, v: int) -> None:
        if v > 0:
            self.owner = owner
        self.v = v


class Leaf(Node):
    pass


def link(p: Node, q: Node) -> None:
    p.nxt = q


a = Node("x", 1)
b = Node("y", 0)
print(a.owner, b.owner, Node.owner, a.nxt)
a.nxt = b
print(a.nxt.v, b.nxt, Node.nxt)
link(b, a)
print(b.nxt.v, Node.nxt is None)
c = Leaf("z", 2)
print(c.owner, c.nxt, Leaf.owner, isinstance(c, Node))
link(c, b)
print(c.nxt.owner, b.nxt.owner)
