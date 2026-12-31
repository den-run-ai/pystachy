def pick(flag):
    return 1 if flag else "one"

for f in (True, False):
    v = pick(f)
    print(v, type(v).__name__)
