class A:
    def __init__(self):
        self.items = []

    def add(self, n: int):
        self.items.append(n)


class B:
    def __init__(self):
        self.items = []

    def add(self, s: str):
        self.items.append(s)


a, b = A(), B()
a.add(1)
b.add("s")
print(a.items, b.items)
