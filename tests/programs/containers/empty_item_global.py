# A module global dict filled by a function that stores list() in it and then appends.
groups = dict()


def add(k, v):
    if k not in groups:
        groups[k] = list()
    groups[k].append(v)


add("x", 1)
add("x", 2)
add("y", 3)
print(groups)
