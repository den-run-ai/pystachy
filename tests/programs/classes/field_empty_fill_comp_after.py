# A field given [] read before its fills: the first, b.xs.append(1), types it, and the list
# comprehension's fill through its own variable o comes after it (#118)
class B:
    def __init__(self) -> None:
        self.xs = []


def run(b: B, bs: list[B]) -> None:
    print(b.xs)
    b.xs.append(1)
    [o.xs.append(len(o.xs) + 2) for o in bs]
    print(b.xs, [o.xs for o in bs])


b = B()
run(b, [b, B()])
