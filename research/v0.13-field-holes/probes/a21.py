class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Bag:
    def __init__(self) -> None:
        self.xs = []

    def reset(self) -> None:
        self.xs = []


b = Bag()
b.reset()
b.xs.append(Item(1))
old = b.xs
b.reset()
b.xs.append(Item(2))

for i in range(10000):
    temporary = Item(i)

print(old[0].n, b.xs[0].n)
