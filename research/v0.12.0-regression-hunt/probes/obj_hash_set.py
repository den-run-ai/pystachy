xs: list[object] = [1, "a", (1, 2), 1.0, True, "a"]
s: set[object] = set()
for x in xs:
    s.add(x)
print(len(s), 1 in s, "a" in s, (1, 2) in s)
d: dict[object, int] = {}
for x in xs:
    d[x] = d.get(x, 0) + 1
print(d)
