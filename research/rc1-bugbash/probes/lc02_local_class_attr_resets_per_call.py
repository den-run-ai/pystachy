def counter():
    class C:
        n = 0
    C.n += 1
    return C.n

print(counter(), counter(), counter())
