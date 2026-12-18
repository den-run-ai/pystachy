# A field typed by its first compiled store, in a function compiled again for its result's join
# (depth 1): the store decides the field again.
class Box:
    def __init__(self):
        self.last = pick(0)

def pick(k):
    return k * 2

def fill1(b, k):
    b.last = k
    if k > 0:
        return k
    return "none"

b = Box()
print(fill1(b, 1), fill1(b, 0), b.last, type(b.last).__name__)
