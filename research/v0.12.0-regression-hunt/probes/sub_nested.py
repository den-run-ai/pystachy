class L(list[int]):
    pass
class D(dict[str, L]):
    pass
d = D()
d["a"] = L([1])
d["a"].append(2)
print(d, d["a"], type(d["a"]).__name__, d == {"a": [1, 2]}, [d] == [{"a": [1, 2]}])
grid: list[list[L]] = [[L([1]), L([2])], [L([3])]]
print(grid, [[x] for row in grid for x in row][0], L([2]) in grid[0], grid[0].index(L([2])))
