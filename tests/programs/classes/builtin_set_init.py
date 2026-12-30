# Constructing objects of a class deriving from set: from each kind of iterable, with and
# without an __init__ of the class, which may call super().__init__() with or without items.
class Bag(set[int]):
    pass


class Chars(set):
    pass


print(repr(Bag()), repr(Bag([3, 1, 2])), repr(Bag((5, 4))), repr(Bag({7, 6})), repr(Bag(frozenset([9]))))
print(repr(Bag(range(3))), repr(Bag(x * x for x in range(4))), repr(Bag({1: "a", 2: "b"})), sorted(Chars("hello")))
print(repr(Bag(Bag([8]))), repr(Bag([1, 1, 1])), len(Chars()))


class Counted(set[int]):
    def __init__(self, items: list[int], label: str) -> None:
        super().__init__(items)
        self.label = label
        self.first = len(self)

    def describe(self) -> str:
        return f"{self.label}: {len(self)} of {self.first}"


c = Counted([4, 4, 5], "c")
c.add(6)
print(c.describe(), repr(c), c.label)


class Lazy(set[int]):
    def __init__(self, n: int) -> None:
        self.n = n
        for i in range(n):
            self.add(i * 10)


z = Lazy(3)
print(repr(z), z.n, sorted(z))


class Reset(set[int]):
    def __init__(self) -> None:
        super().__init__()
        self.add(1)
        super().__init__([2, 3])
        self.size = len(self)


r = Reset()
print(repr(r), r.size)


class Keyed(set[int]):
    def __init__(self, a: list[int], b: int = 1) -> None:
        super().__init__(a)
        self.b = b


k = Keyed([1, 2], b=5)
print(repr(k), k.b, repr(Keyed([])))


class Twice(set[int]):
    def __init__(self, xs: list[int]) -> None:
        super().__init__(x for x in self)
        super().__init__(xs)
        super().__init__([x + 1 for x in self])


print(repr(Twice([1, 2])))
