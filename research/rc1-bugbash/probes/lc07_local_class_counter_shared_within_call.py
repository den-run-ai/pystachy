def build(n: int) -> int:
    class Node:
        count = 0
        def __init__(self) -> None:
            Node.count += 1
    for _ in range(n):
        Node()
    return Node.count

print(build(2), build(5), build(0))
