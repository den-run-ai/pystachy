def find(xs, t, i=0):
    if i < len(xs):
        if xs[i] == t:
            return i
        return find(xs, t, i + 1)
    return None

print(find([5, 6, 7], 7), find([5], 9))
