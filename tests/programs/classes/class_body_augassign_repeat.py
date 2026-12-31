# x *= n right after a class body binds str or bytes x: the repeated value, as x += s folds (#2300).
class V:
    n = 1
    n *= 3
    s = "a"
    s *= 2
    b = b"xy"
    b *= 3
    e = "z"
    e *= 0
    t = "ab"
    t *= 2
    t += "!"


print(V.n, V.s, V.b, repr(V.e), V.t)
print(V().s, type(V.s).__name__)
