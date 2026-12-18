# In a specialization of a class template, __repr__ reads a field that only the specialized
# __init__'s store types, before the call compiles that __init__: the read compiles it first.
from math import sin


class Point:
    def __init__(self, i):
        x = sin(i)
        self.z = x * 2

    def __repr__(self):
        return "Point(%s)" % (self.z,)


print(Point(1))
