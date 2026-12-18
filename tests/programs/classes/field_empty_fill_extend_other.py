# A field given [] and read before its first fill, which extends it with the same-named field of
# another class: that field's type types it, as it types a local extended so (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


class Words:
    def __init__(self) -> None:
        self.xs = ["a", "b"]


def fill(b: Bag, w: Words) -> None:
    print(b.xs)
    b.xs.extend(w.xs)
    print(b.xs)


fill(Bag(), Words())
