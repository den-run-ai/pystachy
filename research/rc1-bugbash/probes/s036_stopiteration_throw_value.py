def g():
    try:
        yield 1
    except ValueError:
        return "handled"
    return "normal"

it = g()
next(it)
try:
    it.throw(ValueError("x"))
except StopIteration as e:
    print(e.value, e.args)
