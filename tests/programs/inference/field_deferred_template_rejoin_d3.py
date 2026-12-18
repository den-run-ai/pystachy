# A field of a class template's specialization that its __repr__ reads before its __init__ is
# compiled, made three calls deep in functions whose results' joins compile the program again.
class Point:
    def __init__(self, i):
        x = i * 2
        self.z = x

    def __repr__(self):
        return "Point(%r)" % (self.z,)

def make3(k):
    p = Point(k)
    print(p)
    if k > 0:
        return k
    return "none"

def make2(k):
    r = make3(k)
    if k > 1:
        return [r]
    return 2.5

def make1(k):
    r = make2(k)
    if k > 2:
        return (r, 0)
    return None

print(make1(3), make1(0))
