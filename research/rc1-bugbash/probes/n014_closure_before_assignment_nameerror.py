def f():
    def g():
        return val
    try:
        r = g()
    except NameError as e:
        r = "NameError"
    val = 3
    return r

print(f())
