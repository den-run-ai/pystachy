# A nested function, a lambda or a nested generator that tests a variable of the function
# around it with isinstance and then reads it as the class tested: the variable is in a cell,
# and the IR check's class proof keeps what the test showed of the cell until a write that may
# change it (PYSTACHY_IRCHECK=1 made each of these an error, the default check a warning).
class Node:
    def __init__(self, v: int) -> None:
        self.v = v


class Leaf(Node):
    def __init__(self, v: int) -> None:
        super().__init__(v)
        self.value = v * 100


class Twig(Leaf):
    def __init__(self, v: int) -> None:
        super().__init__(v)
        self.extra = v + 7


def in_nested(node: Node) -> int:
    def visit() -> int:
        if isinstance(node, Leaf):
            return node.value
        return node.v

    return visit()


def in_lambda(node: Node) -> int:
    f = lambda: node.value if isinstance(node, Leaf) else node.v
    return f()


def in_owner(node: Node) -> int:
    def get() -> Node:
        return node

    if isinstance(node, Leaf):
        return node.value + get().v
    return get().v


def two_levels(node: Node) -> int:
    def visit() -> int:
        if isinstance(node, Twig):
            return node.extra + node.value
        if isinstance(node, Leaf):
            return node.value
        return node.v

    return visit()


def negated(node: Node) -> int:
    def visit() -> int:
        if not isinstance(node, Leaf):
            return node.v
        return node.value

    return visit()


def and_chain(node: Node) -> bool:
    def visit() -> bool:
        return isinstance(node, Leaf) and node.value > 100

    return visit()


def in_loop(nodes: list[Node]) -> int:
    total = 0
    for node in nodes:
        def visit() -> int:
            if isinstance(node, Leaf):
                return node.value
            return node.v

        total += visit()
    return total


def rebound_between_calls(node: Node) -> list[int]:
    def visit() -> int:
        if isinstance(node, Leaf):
            return node.value
        return node.v

    out = [visit()]
    node = Node(9)
    out.append(visit())
    return out


def in_generator(node: Node) -> list[int]:
    def walk():
        if isinstance(node, Leaf):
            yield node.value
        yield node.v

    return list(walk())


def optional_class(node: Node | None) -> int:
    def visit() -> int:
        if node is None:
            return -1
        if isinstance(node, Leaf):
            return node.value
        return node.v

    return visit()


print(in_nested(Leaf(2)), in_nested(Node(3)), in_lambda(Leaf(6)), in_lambda(Node(7)))
print(in_owner(Leaf(2)), in_owner(Node(3)), two_levels(Twig(1)), two_levels(Leaf(2)), two_levels(Node(3)))
print(negated(Leaf(2)), negated(Node(3)), and_chain(Leaf(2)), and_chain(Leaf(1)), and_chain(Node(5)))
print(in_loop([Leaf(1), Node(2), Twig(3)]), rebound_between_calls(Leaf(4)), in_generator(Leaf(5)), in_generator(Node(6)))
print(optional_class(None), optional_class(Leaf(1)), optional_class(Node(2)))
