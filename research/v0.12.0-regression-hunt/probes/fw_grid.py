class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

grid = [[0] * 3 for _ in range(3)]
for i in range(3):
    for j in range(3):
        grid[i][j] = i * 3 + j
grid[1][1] += 100
row = grid[2]
row[0] = -1
print(grid, row is grid[2], [type(r).__name__ for r in grid])
grid.append(Stack([7, 8]))
print(grid[-1], grid[-1][0], len(grid), sum(sum(r) for r in grid))
