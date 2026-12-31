grid = [[1, 2.5], [3, 4]]
print(grid, [type(v).__name__ for row in grid for v in row])
print(sorted(v for row in grid for v in row), max(max(r) for r in grid))
