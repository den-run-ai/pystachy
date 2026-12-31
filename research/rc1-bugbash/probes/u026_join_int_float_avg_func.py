def mean():
    xs = [1, 2]
    xs.append(2.5)
    return sum(xs) / len(xs)

def spread():
    xs = [5, 1]
    xs.append(3.5)
    return max(xs) - min(xs)

print(mean(), spread())
