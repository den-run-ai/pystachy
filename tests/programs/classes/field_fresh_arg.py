# An empty list passed to a class template's parameter that __init__ only stores: each
# object gets its own list, which its first fill types (here a list of the objects).
class Node:
    def __init__(self, pos, ident, links):
        self.pos = pos
        self.ident = ident
        self.links = links


nodes = [Node((i, 0), i, []) for i in range(3)]
nodes[0].links.append(nodes[1])
nodes[0].links.append(nodes[2])
nodes[2].links.append(nodes[0])
print(len(nodes[0].links), nodes[0].links[1].ident, len(nodes[1].links), nodes[2].links[0].pos)
print(nodes[0].links is not nodes[1].links)
by_id = [None] * 3
for n in nodes:
    by_id[n.ident] = n
print([len(n.links) for n in by_id if n is not None])
