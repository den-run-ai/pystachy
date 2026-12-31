def f():
    def g():
        return val
    val = 3
    return g()

print(f())
