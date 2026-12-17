class D(dict[str, int]):
    def keys_sorted(self) -> list[str]:
        return sorted(self)
ds: list[dict[str, int]] = [{"a": 1}, D(b=2), D()]
for d in ds:
    print(type(d).__name__, d, len(d), isinstance(d, D))
ds[1]["c"] = 3
print(ds, ds[1] == {"b": 2, "c": 3}, {"b": 2, "c": 3} in ds, ds.index({}))
m: dict[str, dict[str, int]] = {"x": D(z=1), "y": {}}
m["x"]["w"] = 2
print(m, type(m["x"]).__name__, list(m["x"].items()))
d1 = m["x"]
if isinstance(d1, D):
    print(d1.keys_sorted())
