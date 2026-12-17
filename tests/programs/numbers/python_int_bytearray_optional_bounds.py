# pystachy: python-int
# A bytearray sliced, assigned and deleted by int | None bounds and steps in a module whose ints
# promote: None is a bound left out, as it is in CPython.


class Window:
    def __init__(self, lo: int | None, hi: int | None) -> None:
        self.lo = lo
        self.hi = hi


def show(n: int | None, m: int | None, s: int | None) -> None:
    b = bytearray(b"abcdefgh")
    print(n, m, s, b[n:m], b[n:m:s], b[m:n])
    b[n:m] = b"XY"
    print(b)
    c = bytearray(b"abcdefgh")
    del c[n:m:s]
    print(c)


show(None, 3, None)
show(1, None, 2)
show(None, None, -1)
show(-6, 7, 3)
show(2, 2, None)

w = Window(2, None)
e = bytearray(b"0123456789")
print(e[w.lo:w.hi])
e[w.lo:w.hi] = b"!"
print(e)
w.hi = 1
print(e[w.hi:w.lo])

k: int | None = None
f = bytearray(b"xyz")
print(f[k:], f[:k], f[::k])


def zero(s: int | None) -> None:
    g = bytearray(b"xyz")
    try:
        g[::s] = b""
    except ValueError as exc:
        print("ValueError", exc)


zero(0)
