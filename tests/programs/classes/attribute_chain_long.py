# A chain of 40 attribute reads compiles in time linear in its length: spelling each read's
# dotted name once (loader.dotted, path_of), not once more for every read around it
class B:
    def __init__(self, n: int) -> None:
        self.n = n
        self.v = self
        self.w = self

    def me(self) -> "B":
        return self


b = B(7)
x = b.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w
print(x is b, b.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.me().n)


def f(c: B) -> int:
    return c.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.v.w.n


print(f(b))
