class Bag(set):
    def __init__(self, items, name):
        super().__init__(items)
        self.name = name
    def info(self):
        return f"{self.name}:{len(self)}"

b = Bag([1, 2, 2, 3], "nums")
b.add(4)
print(b.info(), sorted(b))
