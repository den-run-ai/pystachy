class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend(i * i for i in range(4))
print(b.xs)
