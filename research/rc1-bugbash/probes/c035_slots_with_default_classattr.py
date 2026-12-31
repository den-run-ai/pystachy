class Node:
    __slots__ = ("val", "nxt")
    def __init__(self, val: int, nxt: "Node | None" = None) -> None:
        self.val = val
        self.nxt = nxt

n = Node(1, Node(2, Node(3)))
out = []
cur = n
while cur is not None:
    out.append(cur.val)
    cur = cur.nxt
print(out)
