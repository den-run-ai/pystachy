def all_pos(xs):
    if xs:
        return xs[0] > 0 and all_pos(xs[1:])
    return True

print(all_pos([1, 2, 3]), all_pos([1, -2]), all_pos([]))
