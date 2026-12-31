def minmax(xs):
    if len(xs) == 1:
        return xs[0], xs[0]
    lo, hi = minmax(xs[1:])
    return min(lo, xs[0]), max(hi, xs[0])

print(minmax([3, 9, 1, 7]))
