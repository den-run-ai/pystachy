# error: unpacking a list[list[int]] into the arguments of max() is not supported (a tuple's items are): of one item, max() takes its items
# max(*rows) of one row is the largest of its items, of more rows the largest row: two types
m = [[1, 2], [3]]
print(max(*m))
