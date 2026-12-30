# A field that __init__ sets to None and a method later sets to an empty container, which a fill
# after it types: the field holds T | None, as if annotated so.
class Reg:
    def __init__(self):
        self.items = None

    def add(self, k, v):
        if self.items is None:
            self.items = {}
        self.items[k] = v


class Tags:
    def __init__(self):
        self.tags = None

    def tag(self, t):
        if self.tags is None:
            self.tags = set()
        self.tags.add(t)


class Tree:
    def __init__(self):
        self.children = None

    def add(self, t):
        if self.children is None:
            self.children = []
        self.children.append(t)


r = Reg()
r.add("a", 1)
r.add("b", 2)
x = Tags()
x.tag("a")
x.tag("a")
t = Tree()
t.add(1.5)
t.add(2.5)
print(r.items, sorted(x.tags), t.children, Reg().items)
