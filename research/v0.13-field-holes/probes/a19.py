class Node:
    def __init__(self) -> None:
        self.children = []


n = Node()
n.children.append(n)

print(
    len(
        n.children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children
    )
)
