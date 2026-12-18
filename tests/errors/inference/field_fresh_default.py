# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Node:
    def __init__(self, links=[]):
        self.links = links


a = Node([])
a.links.append(1)
print(a.links)
