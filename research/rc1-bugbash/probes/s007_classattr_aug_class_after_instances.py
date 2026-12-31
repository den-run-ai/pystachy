class C:
    n = 1
    label = "x"

objs = [C(), C()]
objs[0].n = 100
C.n += 1
C.label += "y"
print([o.n for o in objs], [o.label for o in objs], C().n)
