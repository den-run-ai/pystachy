class B:
    def __init__(self):
        self.xs = []

    def values(self):
        yield len(self.xs)
        self.xs.append(7)
        yield self.xs[0]


b = B()
it = b.values()
print(len(b.xs))
print(next(it))
print(len(b.xs))
print(next(it))
print(b.xs)
