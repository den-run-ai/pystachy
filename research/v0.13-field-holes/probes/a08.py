class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag, i: str) -> None:
    for x in b.xs:
        print(x)
    values = [b.xs.append(i) for i in range(3)]
    print(len(values))


b = Bag()
fill(b, "outer")
print(b.xs)
