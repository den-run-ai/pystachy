class A:
    def __init__(self):
        self.items = []

    def add(self, n: int):
        xs = self.items
        xs.append(n)
        self.items.append(n + 1)


a = A()
a.add(1)
print(a.items)
