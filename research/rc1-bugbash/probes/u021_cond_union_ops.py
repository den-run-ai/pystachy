def pick(flag):
    return 2 if flag else "ab"

for f in (True, False):
    v = pick(f)
    print(v * 2, v + v, repr(v), isinstance(v, int))
