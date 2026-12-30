# dict() with a ** of a dict whose keys only run time knows (a variable, a call's result, an
# optional dict): CPython evaluates the positional argument, then the keywords' values and the
# ** in their order, raising TypeError for a key that two give once the second is merged, and
# then takes the argument's items and the keywords' after them
log: list[str] = []


def v(tag: str, x: int) -> int:
    log.append(tag)
    return x


def mk(tag: str) -> dict[str, int]:
    log.append(tag)
    return {"m": 1, "y": 7}


def maybe(flag: bool) -> dict[str, int] | None:
    return {"o": 9} if flag else None


def forward(**k: int) -> dict[str, int]:
    return dict(mk("fwd"), **k)


d = {"x": 1}
e = {"y": 2}
print(dict(**e), dict(d, **e), dict(d, **mk("star")))
print(dict(d, z=v("z", 3), **e), dict(d, **e, z=v("z2", 4)), log)
log.clear()
print(dict(mk("pos"), z=v("z", 3), **e), log)
print(dict(**maybe(True)), forward(a=1))
e2 = dict(**e)
e2["y"] = 5
print(e, e2, dict(d, x=0, **e))
for args in ["before", "after"]:
    log.clear()
    try:
        if args == "before":
            print(dict(d, y=v("y", 5), **e))
        else:
            print(dict(d, **e, y=v("y", 6)))
    except TypeError as err:
        print("TypeError", err, log)
try:
    print(dict(d, **maybe(False)))
except TypeError as err:
    print("TypeError", err)
