class Box:
    def __init__(self) -> None:
        self.v: int | None = 1

def gen(b: Box):
    if b.v is not None:
        yield b.v
        yield b.v + 1

b = Box()
g = gen(b)
print(next(g))
b.v = 41
print(next(g))
b2 = Box()
g2 = gen(b2)
next(g2)
b2.v = None
try:
    print(next(g2))
except TypeError:
    print("TypeError")
