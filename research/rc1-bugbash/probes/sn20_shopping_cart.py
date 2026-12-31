class Cart:
    def __init__(self):
        self.items = {}

    def add(self, name, price, qty=1):
        if name in self.items:
            self.items[name][1] += qty
        else:
            self.items[name] = [price, qty]

    def total(self):
        return sum(p * q for p, q in self.items.values())

c = Cart()
c.add("pen", 1.5, 2)
c.add("book", 12.0)
c.add("pen", 1.5)
print(c.items, round(c.total(), 2))
