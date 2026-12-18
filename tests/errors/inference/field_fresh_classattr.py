# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Node:
    links = [0]

    def __init__(self, links):
        self.links = links


n = Node([])
n.links.append(1)
print(n.links, Node.links)
