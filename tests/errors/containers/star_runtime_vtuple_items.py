# error: unpacking a list[list[int]] into the arguments of __main__.lens() is not supported: its *rows would be a tuple of list[int] items, which a tuple of run-time length cannot hold (runtime-length tuple elements must be int, float, bool, str or their optional types, or objects of the program's classes (not exceptions or NamedTuples)); pass the list itself as one argument
# *args of a pack whose length only the run time knows is a runtime-length tuple, whose items
# are scalars, strs or objects of the program's classes; a list of lists passes as one argument
def lens(*rows):
    return [len(r) for r in rows]


m = [[1], [1, 2], [1, 2, 3]]
print(lens(*m))
