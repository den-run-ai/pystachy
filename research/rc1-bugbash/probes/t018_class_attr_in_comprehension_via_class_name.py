class C:
    k = 3

print([C.k * i for i in range(3)])
C.k = 1
print([C.k * i for i in range(3)])
