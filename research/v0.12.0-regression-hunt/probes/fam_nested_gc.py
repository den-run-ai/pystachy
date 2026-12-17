class L(list[int]):
    pass
grid: list[list[int]] = []
for i in range(200):
    grid.append(L([i]) if i % 3 == 0 else [i, i])
s = 0
for row in grid:
    s += sum(row)
print(s, sum(1 for r in grid if isinstance(r, L)), grid[3], type(grid[3]).__name__, grid[-1])
cp = list(grid)
cp[0].append(-1)
print(grid[0], cp[0] is grid[0], grid[:2])
