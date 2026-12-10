# isinstance() narrows a local annotated object, which then supports its type's operations; a
# value boxed from a known type, and min() or max() of narrowed values, need no test of their own
class Box:
    def __init__(self, n: int) -> None:
        self.n = n

    def grow(self) -> int:
        self.n += 1
        return self.n


def describe(v: object) -> str:
    x: object = v
    if isinstance(x, bool):
        return f"bool {not x}"
    if isinstance(x, int):
        return f"int {x + 1} {x * 2} {max(x, 10)} {min(x, 1) + 1} {x > 2} {-x} {abs(x)} {[0] * x}"
    if isinstance(x, float):
        return f"float {x / 2} {round(x)} {x < 1.0}"
    if isinstance(x, str):
        return f"str {x.upper()} {len(x)} {x[0]} {x + '!'} {[c for c in x]}"
    if isinstance(x, Box):
        return f"Box {x.grow()} {x.n}"
    if isinstance(x, (list, tuple)):
        return f"seq {len(x)} {x[0]} {[e for e in x]}"
    if type(x) is set:
        return "set"
    return "other " + repr(x)


xs: list[object] = [True, 3, 2.5, "ab", Box(1), [3, 1, 2], (5, 4), {1}, None]
for x in xs:
    print(describe(x))
print(describe(4), describe("cd"))
