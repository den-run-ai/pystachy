# A field typed by its first compiled store, in a function compiled again for a join (depth 1).
class Box:
    def __init__(self):
        self.items = []
        self.last = pick(0)

def pick(k):
    return k * 2

def fill1(b):
    n = 1
    b.items.append(n)
    b.last = n
    n = 2.5
    return n

b = Box()
print(fill1(b), b.items, b.last, type(b.items[0]).__name__, type(b.last).__name__)
