# A list or dict that a variable holds as its own, given ints and then floats or the reverse,
# holds int | float items: each keeps its type, as in CPython
def appended():
    xs = [1, 2]
    xs.append(2.5)
    print(xs, max(xs), sorted(xs), sum(xs), type(xs[0]).__name__, type(xs[2]).__name__)


def reverse():
    xs = [0.5]
    xs.append(2)
    xs.insert(0, 7)
    print(xs, min(xs))


def stored():
    d = {"a": 1}
    d["b"] = 2.5
    print(d, sum(d.values()))
    xs = [0, 0]
    xs[0] = 2.5
    print(xs)


def filled():
    xs = []
    xs.append(1)
    xs.append(2.5)
    ys = [i for i in range(3)]
    ys.append(0.5)
    zs = list()
    zs.append(3)
    zs.append(0.25)
    print(xs, ys, zs)


def halves(vals):
    out = [0]
    for v in vals:
        out.append(v / 2)
    print(out, sum(out))


def branch(c):
    xs = [1, 2]
    if c:
        xs = [5]
    xs.append(2.5)
    print(xs)


def halving(n):
    x = n
    xs = [x]
    while x > 1:
        x = x / 2
        xs.append(x)
    print(xs)


def mean(n):
    vals = [n]
    vals.append(n / 2)
    return sum(vals) / len(vals)


def counted(n):
    vals = [n]
    vals.append(n / 2)
    return float(len(vals)), max(vals), vals[0]


def grown():
    xs = [1]
    xs += [2.5]
    ys = [0.5]
    ys.extend([2, -3])
    d = {"a": 1}
    d["a"] += 0.5
    zs = [1, 2]
    zs[0] += 0.5
    print(xs, ys, d, zs)


def ints_only():
    xs = [1, 2]
    xs.append(3)
    print(xs, xs[0] + 1)


appended()
reverse()
stored()
filled()
halves([1, 3])
branch(True)
branch(False)
halving(10)
print(mean(6), counted(6))
grown()
ints_only()
laps = [61, 59]
laps.append(60.5)
print(laps, max(laps), min(laps))
