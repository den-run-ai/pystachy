# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] that extends the same-named field of another class, itself given [] and not
# filled yet: no fill types either where the first is read; CPython prints [] [] (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


class Box:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag, x: Box) -> None:
    print(b.xs)
    b.xs.extend(x.xs)
    print(b.xs, x.xs)


fill(Bag(), Box())
