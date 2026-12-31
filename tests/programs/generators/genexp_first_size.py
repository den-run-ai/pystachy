# A generator expression calls iter() on its first iterable where it is made: a set's or a dict's
# iterator records its size then, so a change of size before the first item, or between two, raises
# CPython's RuntimeError at the next item; a change undone by then raises nothing.
def run(label: str, f) -> None:
    try:
        print(label, f())
    except RuntimeError as e:
        print(label, "RuntimeError:", e)


def set_cleared() -> list[int]:
    s = {1, 2, 3}
    g = (x for x in s)
    s.clear()
    return list(g)


def set_grown() -> list[int]:
    s = {1, 2}
    g = (x * 10 for x in s)
    s.add(3)
    return list(g)


def set_restored() -> list[int]:
    s = {1, 2, 3}
    g = (x for x in s)
    s.add(4)
    s.discard(4)
    return sorted(g)


def set_after_first() -> list[int]:
    s = {1, 2, 3}
    g = (x for x in s)
    out = [next(g)]
    s.add(9)
    out.extend(g)
    return out


def dict_cleared() -> list[str]:
    d = {"a": 1, "b": 2}
    g = (k for k in d)
    d.clear()
    return list(g)


def dict_grown() -> list[str]:
    d = {"a": 1}
    g = (k + "!" for k in d if k)
    d["b"] = 2
    return list(g)


def dict_swapped() -> list[int]:
    d = {1: "a"}
    g = (k for k in d)
    del d[1]
    d[2] = "b"
    return list(g)


def untouched() -> int:
    s = {1, 2, 3}
    d = {"x": 4}
    return sum(x for x in s) + len([k for k in d]) + max(v for v in d.values())


run("set_cleared", set_cleared)
run("set_grown", set_grown)
run("set_restored", set_restored)
run("set_after_first", set_after_first)
run("dict_cleared", dict_cleared)
run("dict_grown", dict_grown)
run("dict_swapped", dict_swapped)
run("untouched", untouched)
s0 = {5, 6}
g0 = (x for x in s0)
s0.clear()
run("module", lambda: list(g0))
