def g():
    received = []
    while len(received) < 2:
        received.append((yield len(received)))
    return received

it = g()
print(next(it), it.send("a"))
try:
    it.send("b")
except StopIteration as e:
    print(e.value, e.args)
