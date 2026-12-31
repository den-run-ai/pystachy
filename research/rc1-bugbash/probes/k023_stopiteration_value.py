def count():
    yield 1
    return "done"

g = count()
next(g)
try:
    next(g)
except StopIteration as e:
    print(e.value, e.args)

def gen2():
    x = yield 1
    return x * 2

g2 = gen2()
next(g2)
try:
    g2.send(21)
except StopIteration as e:
    print(e.value)
