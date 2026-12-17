# Special methods bound by another name in the class body, each with the shape its name asks.
class C:
    def __init__(self, v: int):
        self.v = v

    def size(self) -> int:
        return self.v

    def show(self) -> str:
        return f"C({self.v})"

    def has(self, x: int) -> bool:
        return x < self.v

    def same(self, o: "C") -> bool:
        return self.v == o.v

    def minus(self, o: int) -> float:
        return (self.v - o) / 2

    def items(self):
        yield self.v
        yield -self.v

    __len__ = size
    __str__ = show
    __repr__ = show
    __contains__ = has
    __eq__ = same
    __sub__ = minus
    __iter__ = items


c = C(3)
print(len(c), bool(C(0)), str(c), repr(c), f"{c}", [c])
print(2 in c, 5 in c, c == C(3), c != C(3), c == C(4))
print(c - 2, list(c), [x * 2 for x in c])
try:
    print(hash(c))
except TypeError as e:
    print("TypeError", e)
