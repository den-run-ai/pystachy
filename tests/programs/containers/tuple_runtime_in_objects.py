# x in t for a tuple of runtime length whose items are objects: each item in turn is x itself or
# its __eq__ says it equals x (x's own first where x's class derives from the item's), stopping at
# the first that does, as CPython's tuplecontains; also of a union of classes
class A:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, o: object) -> bool:
        print("A.eq", self.n)
        return isinstance(o, A) and o.n == self.n


class Sub(A):
    def __eq__(self, o: object) -> bool:
        print("Sub.eq", self.n)
        return True


class B:
    def __init__(self, s: str) -> None:
        self.s = s


def find(ys: tuple[A, ...], x: A) -> bool:
    return x in ys


def maybe(ys: tuple[A | None, ...], x: A | None) -> bool:
    return x in ys


def either(ys: tuple[A | B, ...], x: A | B) -> bool:
    return x in ys


a = A(2)
print(find((A(1), a, A(3)), a))
print(find((A(1), A(3)), A(2)))
print(find((A(1), A(3)), A(3)))
print(find((A(1), A(2)), Sub(9)))
print(find((A(1), Sub(2)), A(5)))
print(find((), A(1)))
print(maybe((a, None), None), maybe((a,), None), maybe((None,), a))
b = B("q")
items: tuple[A | B, ...] = (A(1), b)
print(either(items, b), either(items, B("q")))
print(either(items, A(1)), either(items, A(4)))
