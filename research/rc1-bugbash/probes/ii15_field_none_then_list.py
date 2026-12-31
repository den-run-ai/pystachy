class Holder:
    def __init__(self):
        self.items = None
    def add(self, x):
        if self.items is None:
            self.items = []
        self.items.append(x)
        return len(self.items)

h = Holder()
print(h.add("a"), h.add("b"), h.items)
