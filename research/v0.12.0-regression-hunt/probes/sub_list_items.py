class L(list[int]):
    def total(self) -> int:
        return sum(self)
a = L([1, 2]); b = L([1, 2]); c = L([3])
xs: list[L] = [a, c]
print(xs, b in xs, xs.index(b), xs.count(b), [x.total() for x in xs], a == b, a == [1, 2])
xs.sort(key=lambda l: -l.total())
print(xs, sorted([c, a]), max(xs, key=len))
