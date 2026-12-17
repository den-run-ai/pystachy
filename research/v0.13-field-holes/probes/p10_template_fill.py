class A:
    def __init__(self):
        self.items = []

    def add(self, x):
        self.items.append(x)


a = A()
a.add(1)
a.add(2)
print(a.items)
