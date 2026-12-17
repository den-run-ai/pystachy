class Base:
    def __init__(self):
        self.xs = []


class Derived(Base):
    def __init__(self):
        self.xs = {}


a = Base()
b = Derived()
a.xs.append(1)
print(a.xs)
print(b.xs)
