class Bag:
    def __init__(self) -> None:
        self.xs = []

    def fill(self) -> None:
        self.xs.clear()
        self.xs.append(1)


b = Bag()
b.fill()
print(b.xs)
