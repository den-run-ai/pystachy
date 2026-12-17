class D(dict[str, int]):
    def first(self) -> str:
        return sorted(self)[0]
a = D(x=1); b = D(x=1); c = D(y=2)
ds: list[D] = [a, c]
print(ds, b in ds, ds.index(b), ds.count(b), [d.first() for d in ds], a == {"x": 1})
m: dict[str, D] = {"one": a, "two": c}
print(m, m["one"] == b, list(m.values()) == [b, c])
