# The names of a class template, whose __init__ has unannotated parameters: C.__name__,
# C.__qualname__ and C.__module__ are its own, as type(x).__name__ of its objects is.
class Pair:
    def __init__(self, a, b):
        self.a = a
        self.b = b


p = Pair(1, "x")
print(Pair.__name__, Pair.__qualname__, Pair.__module__, type(p).__name__, type(Pair(2.5, None)).__qualname__)
