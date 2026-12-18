# Fields of a class template's specializations, which their special methods read as the
# specialization is made, before the call that makes the object compiles its __init__.
from math import sin


class Point:
    def __init__(self, i, k=2):
        x = sin(i)
        self.z = x * k

    def __repr__(self):
        return "Point(%.6f)" % (self.z,)


class Box:
    def __init__(self, v):
        w = [v, v]
        self.items = w

    def __len__(self):
        return len(self.items)

    def __str__(self):
        return "Box" + str(self.items)


class Node:
    def __init__(self, i):
        self.label = i * 2
        self.next = Node(i - 1) if i > 0 else None

    def __repr__(self):
        return "N(%s, %r)" % (self.label, self.next)

    def __eq__(self, other):
        return self.label == other.label

    def __hash__(self):
        return hash(self.label)


print(Point(1), Point(2, 3), Point(0.5))
print(len(Box(1)), Box("a"), Box(2.5), type(Box(1).items[0]).__name__, type(Box(2.5).items[0]).__name__)
print(Node(2), Node(1) == Node(1), len({Node(0), Node(0), Node(3)}))
