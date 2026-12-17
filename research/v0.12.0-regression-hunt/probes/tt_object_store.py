import tomllib

xs: list[object] = [1, 2.5, "s", None, 1]
a: object = xs[0]
print(a is xs[0], xs[0] is xs[4], xs[0] == xs[4], xs.index(1), xs.count(1), 2.5 in xs)
d: dict[str, object] = {"k": 10**3}
v = d["k"]
print(v is d["k"], v == 1000, isinstance(v, int), str(d))
n: object = 5
m: object = n
print(n is m, id(n) == id(m), tomllib.loads("a = 5")["a"] == n)
