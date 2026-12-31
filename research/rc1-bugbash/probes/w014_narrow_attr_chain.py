class Node:
    def __init__(self, v: int, nxt: "Node | None" = None) -> None:
        self.v = v
        self.nxt = nxt

def second(n: Node) -> int:
    if n.nxt is not None and n.nxt.nxt is not None:
        return n.nxt.nxt.v
    if n.nxt:
        return n.nxt.v
    return -1

print(second(Node(1, Node(2, Node(3)))), second(Node(1, Node(2))), second(Node(1)))
