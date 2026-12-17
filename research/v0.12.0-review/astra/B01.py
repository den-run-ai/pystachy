from typing import Any

class Row(list[int]):
    pass

rows: list[list[int]] = [[1]]
rows.append(Row([2]))

plain = [[[7]]]
out: list[Any] = plain[:]

print(type(rows[1]).__name__)
print(out[0][0][0])
