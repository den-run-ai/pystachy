import array

def stats(a):
    n = len(a)
    mean = sum(a) / n
    var = sum((x - mean) ** 2 for x in a) / n
    return mean, var

a = array.array("i", [2, 4, 4, 4, 5, 5, 7, 9])
print(stats(a), max(a), min(a), sorted(a, reverse=True)[:3])
