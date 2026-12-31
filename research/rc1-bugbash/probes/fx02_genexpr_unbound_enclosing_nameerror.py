def f():
    g = (x + i for i in range(2))
    try:
        print(list(g))
    except NameError as e:
        print("NameError", e)
    x = 5

f()
