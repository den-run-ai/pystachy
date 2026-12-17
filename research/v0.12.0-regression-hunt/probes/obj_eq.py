class C:
    def __init__(self, v: int) -> None:
        self.v = v
    def __eq__(self, o: object) -> bool:
        return isinstance(o, C) and o.v == self.v
a: object = C(1)
b: object = C(1)
c: object = 1
print(a == b, a != b, a == c, c == 1, c == 1.0, a is b, a is a)
d: dict[str, object] = {"a": a, "n": 3}
print(d["a"] == b, d["n"] == 3, list(d))
