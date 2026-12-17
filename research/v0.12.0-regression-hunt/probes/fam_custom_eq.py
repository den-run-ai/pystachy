class L(list[int]):
    def __eq__(self, o: object) -> bool:
        return isinstance(o, list) and sum(o) == sum(self)
    def __hash__(self) -> int:
        return 0
xs: list[list[int]] = [[1, 2], L([3])]
print(xs[1] == [1, 2], [1, 2] == xs[1], xs.count([1, 2]), xs.index([1, 2]), [3] in xs)
print(xs == [[3], [3]], [L([2, 1])] == [[3]])
