# error: expected int, got str: 'b.xs' holds int items; annotate the field with their union (self.xs: list[int | str] = ...)
# A field given [] holds the type of its first fill, as an empty list variable does: a later
# item of another type needs an annotation of a union (self.xs: list[int | str] = []) (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.append(1)
b.xs.append("a")
print(b.xs)
