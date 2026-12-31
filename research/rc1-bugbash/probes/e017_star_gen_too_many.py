def f(a, b):
    return a + b

def gen(n):
    for i in range(n):
        yield i

for n in (2, 3, 1):
    try:
        print(f(*gen(n)))
    except TypeError as e:
        print("TypeError", e)
