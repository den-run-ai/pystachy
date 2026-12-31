def add(a, b):
    return a + b

def add3(a: int, b: int, c: int) -> int:
    return a * 100 + b * 10 + c

print(add(*map(int, ["1", "2"])))
print(add3(*map(lambda s: len(s), ["a", "bb", "ccc"])))
