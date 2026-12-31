def f(a, **kw):
    return a, sorted(kw.items())

print(f(1, x=2, y=3))
opts = {"z": 9}
print(f(0, **opts))
