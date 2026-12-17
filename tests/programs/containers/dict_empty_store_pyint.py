# pystachy: python-int
# An empty dict whose first item assignment stores an int past 64 bits or a tuple holding
# -2**63, as key or value: the dict holds them as a dict of that type does (a tuple key or
# value crashed when read, a key past 64 bits raised OverflowError)
d = {}
d[(-9223372036854775808, 1)] = (-9223372036854775808,)
print(d, d[(-9223372036854775808, 1)])
e = {}
e[2**80] = 2**70
e[2**80] += 1
print(e)


def local() -> None:
    f = {}
    f["x"] = (-9223372036854775808,)
    print(f["x"], f)
    g = {}
    g[(-9223372036854775808,)] = "v"
    print(g)
    h = {}
    h[2**80] = "v"
    print(h[2**80], h)
    k = {}
    k["x"] = 2**80
    print(k["x"] + 1)


local()
