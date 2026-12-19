# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
from emods.fresh_node import Node

n = Node([])
n.links.append(1)
print(n.links)
