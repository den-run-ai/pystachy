class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend((1, 2, 3))
print(b.xs)
