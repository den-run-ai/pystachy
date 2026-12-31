class C:
    a = b = 0

C.a = 5
print(C.a, C.b, C().a, C().b)
c = C()
c.b = 7
print(c.a, c.b, C.b)
