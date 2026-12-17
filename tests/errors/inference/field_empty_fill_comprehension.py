# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] read before its only fill, in a comprehension: the comprehension's variable
# i is its own, not the parameter i, so the read is not typed from it; CPython prints 3 and
# [0, 1, 2] (#118)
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
