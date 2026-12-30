# error: items_union_alias.py:6: error: expected int, got float (compiling grow(list[int]) for the call at
# an alias of a parameter's list: an annotation of ys alone would not type the list it holds,
# so the error names none
def grow(xs):
    ys = xs
    ys.append(2.5)
    return ys


print(grow([1]))
