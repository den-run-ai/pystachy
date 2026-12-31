try:
    raise ValueError("a", "b")
except ValueError as e:
    print(e.args[1], e.args[-1], e.args[:1], len(e.args))
