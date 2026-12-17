class A:
    def __init__(self):
        self.items = []

    def add(self, s: str):
        self.items.append(s)


a = A()
for i in range(3000):
    a.add(str(i) * 3)
    b = [str(j) for j in range(5)]
print(len(a.items), a.items[0], a.items[-1], len(b))
