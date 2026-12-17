class Base:
    def __init__(self):
        self.xs = []


class Derived(Base):
    def __init__(self):
        self.xs = [None]


a = Base()
b = Derived()
a.xs.append(7)
print(b.xs[0] is None, a.xs)
