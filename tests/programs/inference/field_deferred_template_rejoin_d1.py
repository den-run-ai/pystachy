# A field of a class template's specialization that its __repr__ reads before its __init__ is
# compiled, made in a function whose result's join compiles the program again.
class Point:
    def __init__(self, i):
        x = i * 2
        self.z = x

    def __repr__(self):
        return "Point(%r)" % (self.z,)

def make1(k):
    p = Point(k)
    print(p)
    if k > 0:
        return k
    return "none"

print(make1(1), make1(0))
