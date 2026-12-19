# A template whose __init__, and a method, make objects of it with fresh empty containers.
class Tree:
    def __init__(self, depth, kids):
        self.depth = depth
        self.kids = kids
        if depth > 0:
            self.kids.append(Tree(depth - 1, []))
            self.kids.append(Tree(depth - 1, []))

    def count(self) -> int:
        return 1 + sum([k.count() for k in self.kids])


class Dir:
    def __init__(self, name, entries):
        self.name = name
        self.entries = entries

    def sub(self, name):
        d = Dir(name, {})
        self.entries[name] = d
        return d


t = Tree(3, [])
print(t.count(), len(t.kids), t.kids[1].kids[0].depth)
root = Dir("/", {})
root.sub("a").sub("b")
root.sub("c")
print(sorted(root.entries), sorted(root.entries["a"].entries), len(root.entries["c"].entries))
