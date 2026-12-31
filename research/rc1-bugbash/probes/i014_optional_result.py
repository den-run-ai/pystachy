def find(xs, target):
    for i, x in enumerate(xs):
        if x == target:
            return i
    return None

r = find([5, 6, 7], 6)
if r is not None:
    print("found", r + 1)
print(find([1], 9))
