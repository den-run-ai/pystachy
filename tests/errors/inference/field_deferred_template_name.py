# error: expected int, got Box(int)
# A class template's specialization whose field its __init__ types at its first store is named
# in messages by the types of the call that made it.
class Box:
    def __init__(self, v):
        self.v = v
        w = v
        self.z = w

b = Box(1)
n: int = b
