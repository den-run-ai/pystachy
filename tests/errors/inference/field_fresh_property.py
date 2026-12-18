# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Node:
    def __init__(self, links):
        self.links = links

    @property
    def links(self):
        return self._links

    @links.setter
    def links(self, v):
        self._links = v


n = Node([])
n.links.append(1)
print(n.links)
