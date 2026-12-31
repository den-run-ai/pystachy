# pystachy: dynamic-any
class C:
    v = None

C.v = 3
print(C.v + 1)
C.v = "s"
print(C.v * 2)
