class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag) -> None:
    for x in b.xs:
        print(x)
    b.xs.extend(b.xs)
    b.xs.append(1)


b = Bag()
fill(b)
print(b.xs)
