# An exception class without annotations whose objects are made, never raised: its args, str()
# and repr() are CPython's, with or without super().__init__()
class Pair(Exception):
    def __init__(self, a, b):
        super().__init__(a, b)
        self.a = a
        self.b = b


class Plain(Exception):
    def __init__(self, a, b):
        self.a = a
        self.b = b


p = Pair(1, 2)
q = Plain(1, "two")
print(p.a + p.b, p.args, str(p), repr(p))
print(q.a, q.b, q.args, str(q), repr(q))
