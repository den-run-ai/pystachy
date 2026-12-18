# error: Node.__init__() of an object that Node(...) was given an empty list for 'links' is not supported: annotate the parameter (links: list[T])
class Node:
    def __init__(self, links):
        self.links = links


n = Node([])
n.links.append(1)
n.__init__([5, 6])
print(n.links)
