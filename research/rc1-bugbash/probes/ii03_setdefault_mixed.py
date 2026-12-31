def f():
    d = {}
    d.setdefault("x", []).append(1)
    d.setdefault("x", []).append(2)
    d.setdefault("y", []).append(3)
    print(d)

f()
