# error: expected int, got float: 'ints' holds int items; annotate it with their union (ints: list[int | float] = ...)
ints = [1, 2]
floats = [1.0, 2.0]
print(ints == floats)
ints.append(2.5)
