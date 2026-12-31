class A:
    base = 10
    double = base * 2
    names = ["x", "y"]
    count = len(names)

print(A.base, A.double, A.count)
A.base = 1
print(A.double)
