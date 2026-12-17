class Bag:
    def __init__(self) -> None:
        self.xs = []


def values(b: Bag):
    yield 1
    print(len(b.xs))
    yield 2


b = Bag()
b.xs.extend(values(b))
print(b.xs)
