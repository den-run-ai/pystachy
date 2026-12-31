class C:
    n = 1

a = C()
b = C()
a.n = 5
print(a.n, b.n, C.n)
C.n = 10
print(a.n, b.n, C.n)
