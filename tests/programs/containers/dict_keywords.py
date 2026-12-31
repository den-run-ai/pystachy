# dict() with keyword arguments: dict(k=v, ...) is the dict of those names and values, in order;
# dict(source, k=v, ...) a new dict of source's items (a dict's, or its (key, value) pairs),
# then the keywords, a name already there keeping its place and taking the keyword's value.
# CPython evaluates source, then the keyword values, and only then takes source's items


def trace(name, value):
    print("eval", name)
    return value


print(dict(a=1, b=2), dict(a=1) == {"a": 1}, len(dict(a=1, b=2)))
user = dict(name="ann", age=31)
print(user, user["name"], user["age"])
print(dict(a=1.5, b=2), dict(a=None, b=1))
print(dict(evens=[0, 2], odds=[1, 3])["odds"])
print(dict(db=dict(host="h", port="1"))["db"]["host"])
base = {"a": 1, "b": 2}
print(dict(base, b=20), dict(base, c=3, d=4))
copy = dict(base, e=5)
copy["a"] = 100
print(base, copy)
print(dict([("a", 1)], b=2, c=3), dict((("a", 1), ("b", 2)), c=3))
print(dict(zip(["x", "y"], [1, 2]), z=0))
print(dict(((k, len(k)) for k in ["ab", "c"]), z=0))
print(dict(trace("src", [("a", 1)]), b=trace("b", 2), c=trace("c", 3)))
late = {"a": 1}


def bump():
    late["late"] = 9
    return 2


print(dict(late, b=bump()))
print(dict(a=1, **{"b": 2}))


def opts(**kw):
    return dict(kw, verbose=True), dict(**kw)


print(opts(a=True, b=False))
print([dict(i=i, sq=i * i) for i in range(3)])


# A name that a ** group repeats is CPython's TypeError as that group merges: after the group's
# values, before a later group runs (after a whole run of keywords that follows a ** group)
def attempt(label, f):
    try:
        print(label, f())
    except TypeError as e:
        print(label, "TypeError:", e)


def kwdict(**kw: int):
    return dict(a=1, **kw)


attempt("display", lambda: dict(a=1, **{"a": 2}))
attempt("two", lambda: dict(a=1, **{"b": 2}, **{"b": 3}))
attempt("after", lambda: dict(**{"b": 2}, b=4))
attempt("kwargs", lambda: kwdict(a=2))
attempt("order", lambda: dict(a=trace("a", 1), **{"a": trace("d1", 2)}, b=trace("b", 3), **{"c": trace("d2", 4)}))
attempt("run", lambda: dict(**{"b": trace("d", 2)}, b=trace("b", 4), c=trace("c", 5)))
attempt("source", lambda: dict([("a", 1)], a=5))
attempt("mapping", lambda: dict({"a": 1}, **{"a": 2}))
attempt("fine", lambda: dict(a=1, **{"b": 2}, c=3))
