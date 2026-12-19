# A chained assignment in the __init__ of a class whose parameter has no annotation: each
# specialization declares every target as a field (#757)
class Box:
    def __init__(self, v):
        self.first = self.last = v


a = Box(1)
b = Box("s")
a.last = 5
print(a.first, a.last, b.first, b.last)
