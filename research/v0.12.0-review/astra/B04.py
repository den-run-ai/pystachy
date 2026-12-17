from typing import Any

class Row(list[int]):
    pass

rows: list[list[int]] = [[1]]
rows.append(Row([2]))

out: list[Any] = rows[:]

print(type(out[1]).__name__)
print(out[1][0])
