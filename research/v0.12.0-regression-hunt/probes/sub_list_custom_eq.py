class L(list[int]):
    def __eq__(self, o: object) -> bool:
        return isinstance(o, list) and sum(o) == sum(self)
a = L([1, 2]); b = L([3])
xs: list[L] = [a]
print(a == [3], a == b, b in xs, xs.index(b), xs.count(b), [3] in xs)
ys: list[list[int]] = [[3]]
print(a in ys, ys.index(a), ys == [a], [a] == ys)
