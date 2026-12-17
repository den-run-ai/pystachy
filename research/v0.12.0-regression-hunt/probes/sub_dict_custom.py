class D(dict[str, int]):
    def __missing__(self, k: str) -> int:
        return len(k)
d = D(a=1)
print(d["a"], d["abc"], d.get("abc"), "abc" in d, d)
ds: list[D] = [d]
print(ds[0]["zz"], ds == [{"a": 1}], {"a": 1} in ds)
