# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Base:
    pass


class Node(Base):
    def __init__(self, links):
        self.links = links


n = Node([])
n.links.append(1)
print(n.links)
