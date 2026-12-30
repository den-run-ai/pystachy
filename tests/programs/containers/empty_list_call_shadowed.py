# A program's own list() is called as the program defines it, not taken for an empty list.
def list():
    return [7]


xs = list()
print(xs)
