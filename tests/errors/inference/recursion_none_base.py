# error: recursion_none_base.py:4: error: cannot infer what find() returns: it calls itself before a return statement does; annotate its return type (-> int | None)
def find(xs, x, i):
    if i < len(xs) and xs[i] != x:
        return find(xs, x, i + 1)
    if i == len(xs):
        return None
    return i


print(find([1, 2, 3], 3, 0), find([1], 5, 0))
