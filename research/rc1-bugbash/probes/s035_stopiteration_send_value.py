def g():
    total = 0
    while True:
        x = yield
        if x is None:
            return total
        total += x

it = g()
next(it)
it.send(3)
it.send(4)
try:
    it.send(None)
except StopIteration as e:
    print(e.value, e.args)
