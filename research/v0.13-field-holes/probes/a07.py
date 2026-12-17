class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b, value):
    for x in b.xs:
        print(x)

    if isinstance(value, str):
        b.xs.append("unused")
    else:
        b.xs.append(42)


b = Bag()
fill(b, 1)
print(b.xs)
