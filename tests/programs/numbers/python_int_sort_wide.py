# pystachy: python-int
# Sorting lists of ints that hold some past 64 bits, long enough for several merge passes:
# negative and positive ones around 64-bit ints, duplicates, -2**63 and 2**63 at the boundary,
# reverse=, and key= whose keys are past 64 bits (sorted by rank, stable among equal keys).

seed = 12345


def rand() -> int:
    global seed
    seed = (seed * 1103515245 + 12345) % 2147483648
    return seed


def value() -> int:
    r = rand() % 9
    if r == 0:
        return 2 ** (64 + rand() % 70) + rand()
    if r == 1:
        return -(2 ** (64 + rand() % 70)) - rand()
    if r == 2:
        return -(2 ** 63)
    if r == 3:
        return 2 ** 63
    if r == 4:
        return 2 ** 100
    return rand() - 1073741824


xs = [value() for _ in range(97)]
ys = sorted(xs)
print(ys[:4], ys[-4:])
print(all(ys[i] <= ys[i + 1] for i in range(len(ys) - 1)), len(ys) == len(xs))
zs = list(xs)
zs.sort(reverse=True)
print(zs == ys[::-1], zs[:3])
print(sum(1 for v in ys if v == 2 ** 100), sum(1 for v in ys if v == -(2 ** 63)))

pairs = [(i, xs[i]) for i in range(len(xs))]
by = sorted(pairs, key=lambda p: p[1] * 3)
print([p[0] for p in by])
by.sort(key=lambda p: -p[1], reverse=True)
print([p[0] for p in by])
ks = sorted(range(len(xs)), key=lambda i: xs[i] if xs[i] % 2 else 2 ** 90)
print(ks)

for n in (1, 2, 3, 5, 8):
    w = [value() for _ in range(n)]
    print(sorted(w) == sorted(w, reverse=True)[::-1], sorted(w)[0] == min(w), sorted(w)[-1] == max(w))
