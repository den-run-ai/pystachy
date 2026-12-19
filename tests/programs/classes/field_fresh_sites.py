# Calls with fresh empty lists from several sites and for several argument types, beside
# calls that pass a list they hold, and a call of the object's class.
class Box:
    def __init__(self, tag, items):
        self.tag = tag
        self.items = items


def make(tag):
    return Box(tag, [])


a = make(1)
b = make("x")
c = Box(2.5, [])
a.items.append("s")
b.items.append(1)
c.items.append(0.5)
held = [7]
d = Box(3, held)
held.append(8)
print(a.tag, a.items, b.tag, b.items, c.tag, c.items, d.items, d.items is held)
print(a.items is not make(1).items)
e = type(a)(4, ["t"])
print(e.tag, e.items, a.items)
