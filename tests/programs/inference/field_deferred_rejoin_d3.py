# A field typed by its first compiled store, in a function compiled again for a join, three calls deep.
class Box:
    def __init__(self):
        self.items = []
        self.last = pick(0)

def pick(k):
    return k * 2

def fill3(b):
    n = 1
    b.items.append(n)
    b.last = n
    n = 2.5
    return n

def fill2(b):
    m = fill3(b)
    m = m + 1
    return m

def fill1(b):
    m = fill2(b)
    m = m + 1
    return m

b = Box()
print(fill1(b), b.items, b.last, type(b.items[0]).__name__, type(b.last).__name__)
