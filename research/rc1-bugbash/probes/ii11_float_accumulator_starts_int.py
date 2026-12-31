def mean(xs):
    s = 0
    for x in xs:
        s += x
    return s / len(xs) if xs else 0

print(mean([1.5, 2.5]), mean([1, 2]), mean([]))
