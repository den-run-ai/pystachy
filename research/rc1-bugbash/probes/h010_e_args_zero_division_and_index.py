for f in (lambda: 1 // 0, lambda: [1][5], lambda: int("x")):
    try:
        f()
    except Exception as e:
        print(type(e).__name__, e.args)
