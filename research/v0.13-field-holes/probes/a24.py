class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag, n: int) -> None:
    if n > 0:
        fill(b, n - 1)
    b.xs.append(n)


b = Bag()
fill(b, 3)
print(b.xs)
