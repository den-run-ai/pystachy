class Three:
    def __iter__(self):
        yield 1
        yield 2
        yield 3

def f(a: int, b: int, c: int) -> int:
    return a + b * c

print(f(*Three()))
print(*Three(), sep=",")
