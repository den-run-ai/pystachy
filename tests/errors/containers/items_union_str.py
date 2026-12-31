# error: items_union_str.py:4: error: expected str, got int: 'names' holds str items; annotate it with their union (names: list[int | str] = ...)
# (a str beside ints: no union is inferred, the error names the annotation)
names = ["a"]
names.append(1)
print(names)
