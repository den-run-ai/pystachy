for e in [Exception(), Exception("a"), Exception("a", "b"), Exception(1, 2.5)]:
    print(repr(str(e)), len(e.args))
