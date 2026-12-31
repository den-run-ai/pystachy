class P:
    __slots__ = ("x", "y")
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

p = P(1, 2)
p.x = 9
print(p.x, p.y)
try:
    p.z = 3
except AttributeError as e:
    print("AttributeError")
