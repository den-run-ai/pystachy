class P:
    __slots__ = ("x",)
    kind = "point"
    def __init__(self, x: int) -> None:
        self.x = x

p = P(1)
print(p.kind, P.kind)
try:
    p.kind = "other"
except AttributeError as e:
    print("AttributeError")
