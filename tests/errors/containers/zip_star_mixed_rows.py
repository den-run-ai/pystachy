# error: zip(*rows) of a list[tuple[int,str]] is not supported: of rows that are lists, strings or tuples of one item type it is
# Each item of zip(*rows) is a column, of one row type's items; tuples of an int and a str give
# columns of two types, which a loop's one variable cannot hold (a, b = zip(*rows) takes them)
pairs = [(1, "a"), (2, "b")]
for column in zip(*pairs):
    print(column)
