class C:
    k = 3
    xs = [1, 2]
    ys = [x * 2 for x in xs]

print(C.ys)
try:
    class D:
        k = 3
        zs = [x * k for x in range(2)]
    print(D.zs)
except NameError as e:
    print("NameError", e)
