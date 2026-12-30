# A class deriving from frozenset takes its items from frozenset.__new__, which the
# constructor's argument reaches before the class's __init__ receives the same argument.
class Named(frozenset[str]):
    def __init__(self, items: list[str]) -> None:
        super().__init__()
        self.count = len(self)
        self.given = len(items)


n = Named(["a", "b", "a"])
print(n.count, n.given, sorted(n), type(n).__name__)


class Plain(frozenset):
    pass


print(repr(Plain([2, 1])), repr(Plain()), repr(Plain(range(3))), repr(Plain(x for x in [5, 5, 6])), repr(Plain({4: 0})))


def given(tag: str) -> list[int]:
    print("items", tag)
    return [2, 1, 2]


def number() -> int:
    print("number")
    return 3


class Seen(frozenset[int]):
    def __init__(self, items: list[int], n: int = 0) -> None:
        print("init", len(self), len(items), n)
        self.n = n


s = Seen(given("a"), n=number())
print(repr(s), s.n)
t = Seen([7])
print(repr(t), t.n)
