# error: a program that reads an exception's args (e.args) cannot key a dict by Point values: a KeyError's args hold its key, which the run time keeps only as its repr here
# the run time's KeyError of a dict or a set keeps its key as its args where the program reads
# them, which it can box as an object value only for numbers, strs, None, Any values and tuples of
# these: a dict or set of the program's objects is rejected in such a program
class Point:
    def __init__(self, x: int) -> None:
        self.x = x


where = {Point(1): "a"}
try:
    print(where[Point(2)])
except KeyError as e:
    print(e.args)
