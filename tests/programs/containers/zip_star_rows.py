# zip(*rows), where only the run time knows how many rows: in a for loop, a comprehension, a
# consumer or a generator expression, the tuple of each row's next item until one row ends;
# rows are lists, strings or tuples of one item type, taken when zip() is called
m = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
print([sum(c) for c in zip(*m)])
print([list(r) for r in zip(*m)])
print(list(zip(*m)))
print(sorted(zip(*[[3, 1], [2, 4]])))
print(max(sum(c) for c in zip(*m)))
for a, b, c in zip(*m):
    print(a, b, c)
print(["".join(c) for c in zip(*["abc", "def", "ghi"])])
print([sum(c) for c in zip(*[(1, 2), (3, 4)])])
print(list(zip(*[[1, 2, 3], [4, 5], [6, 7, 8, 9]])))
empty = [[1]]
empty.clear()
print(list(zip(*empty)))
three = [[1, 2], [3, 4], [5, 6]]
try:
    for a, b in zip(*three):
        print(a, b)
except ValueError as e:
    print("ValueError:", e)
rows = [[1, 2], [3, 4]]
for r in zip(*rows):
    print(r)
    rows[0] = [100, 200, 300]
    rows[1].append(9)
g = (sum(c) for c in zip(*m))
m.append([10, 11, 12])
print(list(g))
for i, col in enumerate(list(zip(*m))):
    print(i, col)
