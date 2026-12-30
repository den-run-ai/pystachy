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
