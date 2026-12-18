# error: Node.__init__() of an object that Node(...) was given an empty list for 'links' is not supported: annotate the parameter (links: list[T])
class Node:
    def __init__(self, links):
        self.links = links


n = Node([])
n.links.append(1)
f = n.__init__
f([5])
print(n.links)
