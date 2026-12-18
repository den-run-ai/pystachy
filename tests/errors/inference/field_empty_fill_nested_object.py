# error: expected list[int], got list[Item]
# A fill whose operand fills the field first with ints: the outer fill's objects are checked
# against list[int], not stored in it unscanned; CPython prints Item (#118)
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
