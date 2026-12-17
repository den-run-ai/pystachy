# A field typed by its first compiled store, three calls deep in functions compiled again for
# their results' joins: in place for the innermost, then by the program's next passes.
class Box:
    def __init__(self):
        self.last = pick(0)

def pick(k):
    return k * 2

def fill3(b, k):
    b.last = k
    if k > 0:
        return k
    return "none"

def fill2(b, k):
    r = fill3(b, k)
    if k > 1:
        return [r]
    return 2.5

def fill1(b, k):
    r = fill2(b, k)
    if k > 2:
        return (r, 0)
    return None

b = Box()
print(fill1(b, 3), fill1(b, 0), b.last, type(b.last).__name__)
