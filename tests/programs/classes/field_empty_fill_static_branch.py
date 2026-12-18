# A field given [] and read before its fills: a fill in a branch that the argument types
# remove (isinstance of another type) does not type it, as for a local; nor does a fill that
# typing the receiver of another field's fill meets (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []
        self.ys = []


def fill(b, value):
    for x in b.xs:
        print(x)
    if isinstance(value, str):
        b.xs.append("unused")
    else:
        b.xs.append(42)


def run(b, flag):
    for y in b.ys:
        print(y)
    if isinstance(flag, str):
        (b if b.xs.append(1) is None else b).ys.append(3)
    b.ys.append(4)


b = Bag()
fill(b, 1)
run(b, 0)
print(b.xs, b.ys)
