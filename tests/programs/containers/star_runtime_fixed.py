# f(*xs) of a function with fixed parameters, where only the run time knows xs's length: the
# items fill the positional parameters (defaults the rest), and a count they do not take raises
# CPython's TypeError at the call, with its message: a missing argument, too many, a keyword
# given twice or unknown, a missing keyword-only one


def area(w, h, d):
    return w * h * d


def power(base, exp=2):
    return base ** exp


def kw_only(a, *, key):
    return (a, key)


def pos_only(a, b, /, c):
    return (a, b, c)


class Rect:
    def resize(self, w, h):
        return w * h


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


def attempt(label, fn):
    try:
        print(label, fn())
    except TypeError as e:
        print(label, "TypeError:", e)


dims = [2, 3, 4]
print(area(*dims))
for n in range(6):
    xs = list(range(1, n + 1))
    attempt(f"power{n}", lambda: power(*xs))
xs = [1, 2]
attempt("dup", lambda: power(*xs, exp=3))
attempt("unknown", lambda: power(*xs[:1], e=3))
attempt("kwonly", lambda: kw_only(*xs[:1]))
attempt("kwonly-given", lambda: kw_only(*xs[:1], key=7))
attempt("kwonly-many", lambda: kw_only(*xs, key=7))
attempt("posonly", lambda: pos_only(*dims))
attempt("posonly-few", lambda: pos_only(*xs))
r = Rect()
for n in range(4):
    attempt(f"resize{n}", lambda: r.resize(*dims[:n]))
for n in range(4):
    attempt(f"point{n}", lambda: Point(*dims[:n]).x)
for line in ["ann 30", "bob", "cy 1 2"]:
    attempt(line, lambda: Point(*line.split()).y)
