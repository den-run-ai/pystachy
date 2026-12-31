for exc in [ValueError("a", 1), KeyError("k"), IndexError(), RuntimeError("x")]:
    try:
        raise exc
    except Exception as e:
        print(type(e).__name__, e.args, str(e))
