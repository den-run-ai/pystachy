# error: zip(*list[list[int]]) is only supported in a for loop, after 'in', or as the argument of list()
# zip() of a run-time number of iterables is a loop's or consumer's iterable, as zip() of fixed
# arguments is, not a value; list(zip(*m)) makes one
m = [[1, 2], [3, 4]]
z = zip(*m)
print(next(z))
