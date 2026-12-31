class A:
    def __init__(self) -> None:
        self.v = 1
class B:
    def __init__(self) -> None:
        self.w = 2

def outer() -> list[int]:
    x: A | B = A()
    def gen():
        if isinstance(x, A):
            yield x.v
            yield x.v * 10
    g = gen()
    out = [next(g)]
    x = B()
    try:
        out.append(next(g))
    except AttributeError:
        out.append(-1)
    return out

print(outer())
