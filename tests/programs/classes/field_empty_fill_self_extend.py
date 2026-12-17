# A field given [] and read before its fills, whose first fill extends it with itself: the
# next fill types it, as the items it extends with are its own (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag) -> None:
    for x in b.xs:
        print(x)
    b.xs.extend(b.xs)
    b.xs.append(1)
    b.xs.extend(b.xs)


b = Bag()
fill(b)
print(b.xs)
