# A list whose items are None, of a comprehension of calls that return None or of a generator
# that yields None, copied into a set or a list whose items may be None: each of its items is
# that None. The typed-IR check must take the list as one of such items.
def nothing() -> None:
    return None


def nones():
    yield None
    yield None


def sets() -> None:
    s = set(nones())
    print(len(s), s, None in s)
    f = frozenset(nones())
    print(len(f), f)
    ns = [nothing() for _ in range(3)]
    g = set(ns)
    print(len(g), g)
    t: set[str | None] = {"a"}
    t.update(ns)
    print(len(t), None in t, "a" in t)
    print(len(t.union(nones())), len({"b"} | t))
    u: set[int | None] = set(nones())
    u.add(2**40)
    u.update(ns)
    print(len(u), None in u, 2**40 in u, 0 in u)
    w: set[tuple[int, str] | None] = {(1, "a")}
    w.update(ns)
    print(len(w), None in w, (1, "a") in w)


def lists() -> None:
    ns = [nothing() for _ in range(2)]
    xs: list[str | None] = ["a"]
    xs.extend(ns)
    xs += ns
    xs.append("b")
    print(xs, xs.count(None), xs.index("b"))
    ys: list[int | None] = [1, None, 2**40]
    ys.extend(ns)
    ys.append(7)
    print(ys, ys.count(None), ys[3] is None, ys.index(7))
    fs: list[float | None] = [1.5]
    fs.extend(ns)
    fs.append(2.5)
    print(fs, len(fs))


sets()
lists()
