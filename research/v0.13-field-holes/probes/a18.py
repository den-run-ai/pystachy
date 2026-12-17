class Op:
    pass


class A(Op):
    pass


class B(Op):
    pass


class C(Op):
    pass


class Bag:
    def __init__(self) -> None:
        self.xs = []


def put(b: Bag, x: Op) -> None:
    if isinstance(x, (A, B)):
        b.xs.append(x)


b = Bag()
put(b, A())
put(b, B())
put(b, C())
print(len(b.xs))
print(type(b.xs[0]).__name__, type(b.xs[1]).__name__)
