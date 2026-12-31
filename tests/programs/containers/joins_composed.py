# The item join (ints and floats in a variable's own list) and the rows join (rows of number
# literals) compose: in module code in either order, in one function and across functions
def mean():
    vals = [1, 2]
    vals.append(2.5)
    return sum(vals) / len(vals)


def table():
    rows = [[12, 15], [14, 18.5]]
    ys = [1]
    ys.append(0.5)
    more = {"a": [1], "b": [0.25]}
    print(rows, ys, more)


grid = [[1.5], [2, 3]]
xs = [1, 2]
xs.append(2.5)
week = {"mon": [12, 15], "tue": [14, 18.5]}
print(grid, xs, week["tue"], mean())
table()
