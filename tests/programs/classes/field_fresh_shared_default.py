# Another parameter's default list stays the one object that CPython's calls share.
class Node:
    def __init__(self, links, tags=[1]):
        self.links = links
        self.tags = tags


a = Node([])
b = Node([])
a.links.append(2)
a.tags.append(3)
print(a.links, b.links, b.tags, a.tags is b.tags)
