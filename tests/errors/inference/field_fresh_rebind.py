# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Node:
    def __init__(self, ident, links):
        links = [ident]
        self.links = links


n = Node(7, [])
n.links.append(8)
print(n.links)
