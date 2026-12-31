def diffs(xs):
    last = None
    out = []
    for x in xs:
        if last is not None:
            out.append(x - last)
        last = x
    return out

print(diffs([1, 4, 9, 16]))
