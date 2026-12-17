class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend(
    [Item(7)] if b.xs.append(1) is None else [Item(8)]
)
print(type(b.xs[1]).__name__)
