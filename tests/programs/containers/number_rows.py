# Rows of int and float literals in one display, the first of one kind and a later one of the
# other, are lists of int | float: each item keeps its type, as in CPython
week = {"mon": [12, 15, 11], "tue": [14, 18.5, 13], "wed": []}
for day, row in week.items():
    print(day, row, max(row) if row else None, sorted(row), sum(row))
m = [[1.5, 2.5], [1, 2], [-3, +0.5]]
print(m, [type(x).__name__ for x in m[1]], [min(r) for r in m])
m[1].append(7)
m.append([0.25])
print(m, len(m), m[2][0] * 2)


def scores():
    return {"ana": [95, 88], "ben": [72, 65.5]}


for name, marks in scores().items():
    print(name, sum(marks) / len(marks))
