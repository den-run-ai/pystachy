class A:
    def __init__(self):
        self.items = []

    def add(self, s: str):
        self.items.append(s)

    def reset(self):
        self.items = []


a = A()
a.add("p")
a.reset()
a.add("q")
print(a.items)
