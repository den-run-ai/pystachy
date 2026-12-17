class A:
    def __init__(self):
        self.items = []

    def add(self, n: int):
        self.items.append(n)


a = A()
print(a.items, len(a.items))
a.add(2)
print(a.items)
