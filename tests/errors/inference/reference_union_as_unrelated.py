# error: expected Node, got A | Other
class Node:
    pass


class A(Node):
    pass


class Other:
    pass


def up(v: A | Other) -> Node:
    # (Other does not derive from Node)
    return v


print(up(A()) is not None)
