def g():
    try:
        raise ValueError("v")
    except ValueError as e:
        yield str(e)
    yield "after"

print(list(g()))
