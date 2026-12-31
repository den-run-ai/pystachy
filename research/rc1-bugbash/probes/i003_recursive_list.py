def flatten(xs):
    if not xs:
        return []
    return [xs[0] * 2] + flatten(xs[1:])

print(flatten([1, 2, 3]))
