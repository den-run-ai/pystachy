# A class template's methods that the program never calls store a generic helper's result in a
# field: the helper is not compiled for them (it fails for every argument). A method that runs
# gives its new field the helper's result type for each specialization


def broken(x):
    return x.missing


def twice(x):
    return x * 2


class P:
    def __init__(self, n):
        self.n = n

    def never(self, v):
        self.n = broken(1)

    def unused(self):
        self.m = broken(self.n)


class Q:
    def __init__(self, n):
        self.n = n

    def later(self):
        self.m = twice(self.n)


p = P(3)
print(p.n)
a = Q(3)
a.later()
print(a.n, a.m)
b = Q("ab")
b.later()
print(b.n, b.m)
