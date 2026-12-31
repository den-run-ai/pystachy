# a, b = zip(*rows): each name takes a column, a tuple; of rows that are tuples of other item
# types too (each column of one), and CPython's ValueError where rows is empty or has a number
# of columns other than the names'
pairs = [(1, "a"), (2, "b"), (3, "c")]
nums, letters = zip(*pairs)
print(nums, letters, sum(nums), "".join(letters))
rows = [("x", 1, 2.5), ("y", 2, 3.5)]
names, counts, weights = zip(*rows)
print(names, counts, weights)
xs, ys = zip(*[[1, 2], [3, 4], [5, 6]])
print(xs, ys)
for bad in [pairs[:0], pairs[:1]]:
    try:
        n1, s1 = zip(*bad)
        print(n1, s1)
    except ValueError as e:
        print("ValueError:", e)
for wide in [[(1, 2, 3)], [(4, 5, 6), (7, 8, 9)]]:
    try:
        a, b = zip(*wide)
        print(a, b)
    except ValueError as e:
        print("ValueError:", e)
narrow = [(1,)]
try:
    c, d = zip(*narrow)
except ValueError as e:
    print("ValueError:", e)
try:
    e, f = zip(*[[1, 2, 3], [4, 5, 6]])
except ValueError as e:
    print("ValueError:", e)
