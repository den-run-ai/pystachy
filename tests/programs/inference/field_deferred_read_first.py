# Fields typed by their first compiled store (pick(k), describe(k): unannotated helpers), read
# first by annotated functions, through conditional expressions and nested calls.
def pick(k):
    return k * 2


class Node:
    def __init__(self, k: int) -> None:
        self.last = pick(k)
        self.name = describe(k)


def describe(k):
    return "n" + str(k)


def peek2(n: Node, k: int) -> int:
    return n.last if k % 2 == 0 else -n.last


def peek1(n: Node, k: int) -> int:
    return peek2(n, k + 1) + (peek2(n, k) if k else 0)


def label(n: Node) -> str:
    return n.name + "!" if n.last > 0 else n.name


n = Node(3)
print(peek1(n, 0), peek1(n, 1), label(n), n.last, n.name)
