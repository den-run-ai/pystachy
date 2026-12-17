class Node:
    def __init__(self, name: str):
        self.name = name
        self.kids = []

    def adopt(self, other: "Node"):
        other.kids.append(self)


r = Node("r")
Node("a").adopt(r)
Node("b").adopt(r)
for i in range(2000):
    Node(str(i)).adopt(Node("t"))
print([k.name for k in r.kids])
