from dataclasses import dataclass

@dataclass
class Node:
    val: int
    next: "Node | None" = None

def length(n: Node | None) -> int:
    c = 0
    while n is not None:
        c += 1
        n = n.next
    return c

print(length(Node(1, Node(2, Node(3)))), length(None))
