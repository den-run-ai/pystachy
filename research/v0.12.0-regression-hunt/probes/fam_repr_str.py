class L(list[int]):
    def __repr__(self) -> str:
        return "L" + super().__repr__()
class D(dict[str, int]):
    def __repr__(self) -> str:
        return "D" + super().__repr__()
xs: list[list[int]] = [L([1]), [2]]
ds: list[dict[str, int]] = [D(a=1), {"b": 2}]
print(xs, str(xs), repr(xs[0]), f"{xs[0]}", ds, str(ds[0]))
m: dict[str, list[int]] = {"k": L([5])}
print(m, list(m.values()))
