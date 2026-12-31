def gen():
    yield 1
    yield 2
    yield 3

a, b = 0, 0
for v in gen():
    a, b = b, a + v
print(a, b)
