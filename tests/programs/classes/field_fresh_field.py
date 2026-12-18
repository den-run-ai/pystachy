# A class template's object made with a fresh empty list, stored in another class's field.
class Node:
    def __init__(self, ident, links):
        self.ident = ident
        self.links = links


class Hex:
    def __init__(self, n):
        self.root = Node(0, [])
        self.all = [self.root]
        for i in range(1, n):
            node = Node(i, [])
            self.root.links.append(node)
            self.all.append(node)


h = Hex(4)
print(len(h.root.links), [x.ident for x in h.all], h.root.links[2].ident)
