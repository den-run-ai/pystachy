class S(set):
    pass

a = S([1, 2, 3])
b = S([2, 3, 4])
u = a | b
i = a & b
print(sorted(u), sorted(i), type(u).__name__, a <= u, a.issubset(u))
