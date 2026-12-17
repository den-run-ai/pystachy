# pystachy: dynamic-any
from typing import Any

grid: Any = [[0] * 3 for _ in range(3)]
grid[1][2] = "x"
grid[0][0] += 5
row = grid[2]
row.append(9)
print(grid, len(grid[2]), [len(r) for r in grid], grid[0] + grid[1])
flat = [c for r in grid for c in r]
print(flat, flat.count(0), flat.index("x"))
